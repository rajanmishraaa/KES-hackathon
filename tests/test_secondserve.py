import io
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.db import IST, get_connection, init_db, to_utc_str, transaction
from app.main import app
from app.parser import parse_donor_message, regex_parse_message
from seed import seed_database


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_secondserve.db"
    uploads_dir = tmp_path / "uploads"
    monkeypatch.setenv("SECONDSERVE_DB_PATH", str(db_file))
    monkeypatch.setenv("SECONDSERVE_UPLOADS_DIR", str(uploads_dir))
    monkeypatch.setenv("HOLD_SECONDS", "900")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    init_db(str(db_file))

    conn = get_connection(str(db_file))
    try:
        with transaction(conn):
            conn.execute("INSERT INTO users (id, name, role) VALUES (1, 'Donor One', 'donor')")
            conn.execute("INSERT INTO users (id, name, role) VALUES (2, 'Donor Two', 'donor')")
            conn.execute("INSERT INTO users (id, name, role) VALUES (3, 'Claimer One', 'claimer')")
            conn.execute("INSERT INTO users (id, name, role) VALUES (4, 'Claimer Two', 'claimer')")
    finally:
        conn.close()

    with TestClient(app) as test_client:
        yield test_client


def _future_iso(minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def test_frontend_and_users_endpoint(client):
    home = client.get("/")
    assert home.status_code == 200
    assert "SecondServe" in home.text

    for asset in [
        "/static/styles.css",
        "/static/app.js",
        "/static/images/logo.png",
        "/static/images/favicon.png",
        "/static/images/hero-claimer.jpg",
        "/static/images/hero-donor.jpg",
        "/static/images/thali.jpg",
        "/static/images/biryani.jpg",
        "/static/images/chicken-biryani.jpg",
        "/static/images/paneer-naan.jpg",
        "/static/images/sandwiches.jpg",
        "/static/images/rice-bowl.jpg",
        "/static/images/samosa.jpg",
        "/static/images/vada-pav.jpg",
        "/static/images/pav-bhaji.jpg",
        "/static/images/idli.jpg",
        "/static/images/dosa.jpg",
        "/static/images/pizza.jpg",
        "/static/images/burger.jpg",
        "/static/images/noodles.jpg",
        "/static/images/cake.jpg",
        "/static/images/fruit.jpg",
        "/static/images/poha.jpg",
        "/static/images/upma.jpg",
        "/static/images/chole-bhature.jpg",
        "/static/images/rajma-chawal.jpg",
        "/static/images/dal-rice.jpg",
        "/static/images/pulao.jpg",
        "/static/images/aloo-paratha.jpg",
        "/static/images/misal-pav.jpg",
        "/static/images/dhokla.jpg",
        "/static/images/gulab-jamun.jpg",
        "/static/images/chicken-curry.jpg",
        "/static/images/fallback.jpg",
        "/static/images/empty-state.jpg",
    ]:
        res = client.get(asset)
        assert res.status_code == 200

    users = client.get("/users").json()
    assert len(users) == 4
    assert sum(1 for u in users if u["role"] == "donor") == 2
    assert sum(1 for u in users if u["role"] == "claimer") == 2


def test_create_and_filter_listings_ist_display_and_unknown_allergens(client):
    r1 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Veg Pulao",
            "total": 10,
            "diet": "veg",
            "location": "Indiranagar",
            "allergens": ["cashews"],
            "expires_at": _future_iso(120),
        },
    )
    assert r1.status_code == 201
    assert r1.json()["expires_at"].endswith("+05:30")
    assert r1.json()["allergens_unknown"] is False

    r2 = client.post(
        "/listings",
        json={
            "donor_id": 2,
            "food": "Tofu Salad",
            "total": 5,
            "diet": "vegan",
            "location": "Koramangala",
            "allergens": ["soy", "peanuts"],
            "expires_at": _future_iso(60),
        },
    )
    assert r2.status_code == 201

    r3 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Mystery Snack Box",
            "total": 4,
            "diet": "veg",
            "location": "Hall C",
            "allergens": None,
            "allergens_unknown": True,
            "expires_at": _future_iso(90),
        },
    )
    assert r3.status_code == 201
    assert r3.json()["allergens_unknown"] is True

    # Sorted by expiry ascending: Tofu Salad (60m), Mystery Snack Box (90m), Veg Pulao (120m)
    feed = client.get("/listings").json()
    assert [item["food"] for item in feed] == ["Tofu Salad", "Mystery Snack Box", "Veg Pulao"]

    # Filter by diet
    vegan_feed = client.get("/listings", params={"diet": "vegan"}).json()
    assert [item["food"] for item in vegan_feed] == ["Tofu Salad"]

    # Exclude allergens hides matching allergens AND unknown allergens
    no_peanuts = client.get("/listings", params={"exclude_allergens": "peanuts"}).json()
    assert [item["food"] for item in no_peanuts] == ["Veg Pulao"]


def test_claim_rejects_invalid_qty_and_verify_rules(client):
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Idli Boxes",
            "total": 4,
            "diet": "veg",
            "location": "Jayanagar",
            "allergens": [],
            "expires_at": _future_iso(60),
        },
    ).json()

    # Reject qty below 1
    bad_qty = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 0},
    )
    assert bad_qty.status_code == 422

    # Valid claim
    claim_res = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 3},
    )
    assert claim_res.status_code == 201
    claim = claim_res.json()
    assert claim["status"] == "reserved"
    assert claim["created_at"].endswith("+05:30")
    assert claim["hold_until"].endswith("+05:30")

    # Claimer can list their claims
    claimer_claims = client.get("/claims", params={"claimer_id": 3}).json()
    assert len(claimer_claims) == 1
    assert claimer_claims[0]["pickup_code"] == claim["pickup_code"]

    # Wrong donor cannot verify
    wrong_donor = client.post(
        "/claims/verify",
        json={"donor_id": 2, "pickup_code": claim["pickup_code"]},
    )
    assert wrong_donor.status_code == 403

    # Correct donor verifies once
    ok = client.post(
        "/claims/verify",
        json={"donor_id": 1, "pickup_code": claim["pickup_code"]},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "collected"

    # Second verify fails
    again = client.post(
        "/claims/verify",
        json={"donor_id": 1, "pickup_code": claim["pickup_code"]},
    )
    assert again.status_code == 409

    # Stats reflect collected meal
    stats = client.get("/stats").json()
    assert stats["meals_saved"] == 3
    assert stats["meals_recovered_from_no_shows"] == 0
    assert stats["top_donors"][0]["donor_id"] == 1
    assert stats["top_donors"][0]["meals_saved"] == 3


def test_concurrent_claims_for_last_portions(client):
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Masala Dosa Packs",
            "total": 2,
            "diet": "veg",
            "location": "HSR Layout",
            "allergens": [],
            "expires_at": _future_iso(60),
        },
    ).json()

    barrier = threading.Barrier(2)

    def attempt_claim(claimer_id: int) -> int:
        with TestClient(app) as local_client:
            barrier.wait(timeout=5)
            resp = local_client.post(
                "/claims",
                json={"listing_id": listing["id"], "claimer_id": claimer_id, "qty": 2},
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt_claim, 3)
        f2 = pool.submit(attempt_claim, 4)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [201, 409]

    # Stock should be 0 now, so listing no longer appears in active feed
    feed = client.get("/listings").json()
    assert all(item["id"] != listing["id"] for item in feed)


def test_expired_hold_restores_stock_once(client, monkeypatch):
    monkeypatch.setenv("HOLD_SECONDS", "1")
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Chapati Curry Meals",
            "total": 5,
            "diet": "veg",
            "location": "BTM Layout",
            "allergens": ["gluten"],
            "expires_at": _future_iso(60),
        },
    ).json()

    claim = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 3},
    ).json()
    assert claim["status"] == "reserved"

    # Wait for hold_until to pass
    time.sleep(1.2)

    # Reading feed triggers hold expiry and restores 3 portions
    feed = client.get("/listings").json()
    assert len(feed) == 1
    assert feed[0]["remaining"] == 5

    # Verify with pickup code now fails because claim is expired
    verify_resp = client.post(
        "/claims/verify",
        json={"donor_id": 1, "pickup_code": claim["pickup_code"]},
    )
    assert verify_resp.status_code == 409

    # Calling stats and feed again must not restore stock a second time
    stats = client.get("/stats").json()
    assert stats["meals_recovered_from_no_shows"] == 3
    assert stats["meals_saved"] == 0

    feed_again = client.get("/listings").json()
    assert feed_again[0]["remaining"] == 5


def test_ai_parser_fallback_and_gemini_path(client, monkeypatch):
    # 1. No API key -> regex fallback extracts structured fields
    monkeypatch.setenv("GEMINI_API_KEY", "")
    r_no_key = client.post(
        "/listings/parse",
        json={"text": "40 veg thalis at Hall B, good till 4 pm"},
    )
    assert r_no_key.status_code == 200
    data = r_no_key.json()
    assert data["source"] == "regex_fallback"
    assert data["total"] == 40
    assert data["diet"] == "veg"
    assert data["location"] == "Hall B"
    assert "thalis" in data["food"].lower()
    assert data["expires_at"] is not None

    # 2. Unstructured text with no key -> empty_fallback
    r_empty = client.post("/listings/parse", json={"text": "???"})
    assert r_empty.status_code == 200
    assert r_empty.json()["source"] == "empty_fallback"

    # 3. Gemini timeout -> falls back gracefully
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")

    def raise_timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "post", raise_timeout)
    r_timeout = client.post(
        "/listings/parse",
        json={"text": "20 vegan paneer wraps at Main Canteen till 6 pm"},
    )
    assert r_timeout.status_code == 200
    assert r_timeout.json()["source"] == "regex_fallback"
    assert r_timeout.json()["total"] == 20

    # 4. Gemini bad JSON -> falls back gracefully
    class BadResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "not-json"}]}}]}

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: BadResp())
    r_bad = client.post(
        "/listings/parse",
        json={"text": "15 veg samosas at Audi Foyer till 5 pm"},
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["source"] == "regex_fallback"
    assert "gluten" in (r_bad.json()["allergens"] or [])

    # 5. Valid Gemini response -> source == "gemini"
    class GoodResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        '{"food": "Veg Thalis", "total": 40, "diet": "veg", '
                                        '"location": "Hall B", "expires_at": "2099-12-16T16:00:00+05:30", '
                                        '"allergens": ["dairy", "gluten"]}'
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: GoodResp())
    r_ok = client.post(
        "/listings/parse",
        json={"text": "40 veg thalis at Hall B, good till 4 pm"},
    )
    assert r_ok.status_code == 200
    ok_data = r_ok.json()
    assert ok_data["source"] == "gemini"
    assert ok_data["food"] == "Veg Thalis"
    assert ok_data["total"] == 40
    assert ok_data["allergens"] == ["dairy", "gluten"]

    # 6. Groq parser path when Gemini key is absent
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    class GoodGroqResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"food": "Paneer Wraps", "total": 25, "diet": "veg", '
                                '"location": "Hall A", "expires_at": "2099-12-16T18:00:00+05:30", '
                                '"allergens": ["dairy", "gluten"]}'
                            )
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: GoodGroqResp())
    r_groq = client.post(
        "/listings/parse",
        json={"text": "25 paneer wraps at Hall A till 6 pm"},
    )
    assert r_groq.status_code == 200
    assert r_groq.json()["source"] == "groq"
    assert r_groq.json()["food"] == "Paneer Wraps"
    assert r_groq.json()["total"] == 25


def test_past_expiry_asks_donor_to_fix_instead_of_guessing(monkeypatch):
    # At 17:00 IST, "good till 4 pm" has already passed today
    five_pm_ist = datetime(2026, 12, 16, 17, 0, tzinfo=IST)

    # 1. Regex fallback must not roll "4 pm" to tomorrow
    reg = regex_parse_message("40 veg thalis at Hall B, good till 4 pm", now_ist=five_pm_ist)
    assert reg.expires_at is None
    assert reg.warning is not None
    assert "passed" in reg.warning.lower()

    # 2. Even if an LLM guesses tomorrow for "4 pm", validator rejects the guess
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    class GuessedTomorrowResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"food": "Veg Thalis", "total": 40, "diet": "veg", '
                                '"location": "Hall B", "expires_at": "2026-12-17T16:00:00+05:30", '
                                '"allergens": ["dairy"]}'
                            )
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: GuessedTomorrowResp())
    parsed = parse_donor_message("40 veg thalis at Hall B, good till 4 pm", now_ist=five_pm_ist)
    assert parsed.source == "groq"
    assert parsed.expires_at is None
    assert parsed.warning is not None
    assert "fix" in parsed.warning.lower() or "passed" in parsed.warning.lower()


def test_chat_endpoint_groq_gpt_120b_and_fallback(client, monkeypatch):
    # Add an active listing so live context has data
    client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Veg Thalis",
            "total": 10,
            "diet": "veg",
            "location": "Hall B",
            "allergens": ["dairy"],
            "expires_at": _future_iso(90),
        },
    )

    # 1. Without GROQ_API_KEY -> graceful fallback listing live food
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r_no_key = client.post("/chat", json={"message": "What food is available?"})
    assert r_no_key.status_code == 200
    no_key_data = r_no_key.json()
    assert no_key_data["model"] == "openai/gpt-oss-120b"
    assert no_key_data["source"] == "fallback"
    assert "Veg Thalis" in no_key_data["reply"]

    # 2. With GROQ_API_KEY -> calls Groq using openai/gpt-oss-120b
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    captured = {}

    class GoodChatResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "There are 10 Veg Thalis at Hall B (contains dairy)."
                        }
                    }
                ]
            }

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["json"] = kwargs.get("json")
        return GoodChatResp()

    monkeypatch.setattr(httpx, "post", fake_post)
    r_ok = client.post("/chat", json={"message": "Any veg food?"})
    assert r_ok.status_code == 200
    assert r_ok.json()["source"] == "groq"
    assert r_ok.json()["model"] == "openai/gpt-oss-120b"
    assert captured["json"]["model"] == "openai/gpt-oss-120b"
    assert "Veg Thalis" in r_ok.json()["reply"]

    # 3. Timeout on Groq -> falls back without crashing
    def raise_timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "post", raise_timeout)
    r_err = client.post("/chat", json={"message": "Any veg food?"})
    assert r_err.status_code == 200
    assert r_err.json()["source"] == "fallback"
    assert "Veg Thalis" in r_err.json()["reply"]


def test_seed_creates_expected_records(tmp_path):
    db_file = tmp_path / "seed_test.db"
    seed_database(str(db_file))
    conn = get_connection(str(db_file))
    try:
        donors = conn.execute("SELECT name FROM users WHERE role = 'donor'").fetchall()
        claimers = conn.execute("SELECT name FROM users WHERE role = 'claimer'").fetchall()
        listings = conn.execute(
            "SELECT food, location, included_items, calories, protein_g, carbs_g, fat_g, nutrition_source FROM listings"
        ).fetchall()
        now_str = to_utc_str(datetime.now(timezone.utc))
        future_listings = conn.execute(
            "SELECT COUNT(*) FROM listings WHERE expires_at > ?", (now_str,)
        ).fetchone()[0]
        assert len(donors) == 2
        assert len(claimers) == 2
        assert len(listings) == 20
        assert future_listings == 20
        donor_names = {r["name"] for r in donors}
        assert "Spice Garden Restaurant" in donor_names
        assert "Sunrise Bakery & Caterers" in donor_names
        joined_locs = " ".join(r["location"] for r in listings)
        for area in ("Kandivali", "Borivali", "Malad", "Andheri", "Bandra"):
            assert area in joined_locs
        food_names = {r["food"].lower() for r in listings}
        for dish in (
            "vada pav", "pav bhaji", "masala dosa", "idli sambar", "kanda poha",
            "rava upma", "chole bhature", "rajma chawal", "dal rice", "veg pulao",
            "aloo paratha", "misal pav", "khaman dhokla", "gulab jamun", "chicken curry",
        ):
            assert dish in food_names
        thali_rows = [r for r in listings if "thali" in r["food"].lower()]
        assert len(thali_rows) == 1
        assert thali_rows[0]["included_items"] is not None
        assert "roti" in thali_rows[0]["included_items"]
        assert "gulab jamun" in thali_rows[0]["included_items"]
        assert thali_rows[0]["calories"] is not None and thali_rows[0]["calories"] > 0
        assert thali_rows[0]["protein_g"] is not None
        assert thali_rows[0]["carbs_g"] is not None
        assert thali_rows[0]["fat_g"] is not None
        assert thali_rows[0]["nutrition_source"] == "ai"

        # Re-running seed_database must not duplicate listings
        seed_database(str(db_file))
        count_after_rerun = conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        assert count_after_rerun == 20
    finally:
        conn.close()


def test_cancel_reservation_rules_and_stats(client):
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Veg Biryani",
            "total": 5,
            "diet": "veg",
            "location": "Hall A",
            "allergens": [],
            "expires_at": _future_iso(60),
        },
    ).json()

    claim = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 3},
    ).json()

    # Wrong claimer cannot cancel
    wrong_claimer = client.post(
        f"/claims/{claim['id']}/cancel",
        json={"claimer_id": 4},
    )
    assert wrong_claimer.status_code == 403

    # Original claimer cancels once -> restores 3 portions
    cancel_ok = client.post(
        f"/claims/{claim['id']}/cancel",
        json={"claimer_id": 3},
    )
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "cancelled"

    feed = client.get("/listings").json()
    assert feed[0]["remaining"] == 5

    # Double cancel fails and does not add stock again
    cancel_again = client.post(
        f"/claims/{claim['id']}/cancel",
        json={"claimer_id": 3},
    )
    assert cancel_again.status_code == 409
    assert client.get("/listings").json()[0]["remaining"] == 5

    # Cancelled code cannot be verified
    verify_cancelled = client.post(
        "/claims/verify",
        json={"donor_id": 1, "pickup_code": claim["pickup_code"]},
    )
    assert verify_cancelled.status_code == 409

    # Cancellations do not count as saved or no-show recoveries
    stats = client.get("/stats").json()
    assert stats["meals_saved"] == 0
    assert stats["meals_recovered_from_no_shows"] == 0


def test_cancel_after_expiry_does_not_double_restore(client, monkeypatch):
    monkeypatch.setenv("HOLD_SECONDS", "1")
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Fruit Bowls",
            "total": 5,
            "diet": "vegan",
            "location": "Library",
            "allergens": [],
            "expires_at": _future_iso(60),
        },
    ).json()

    claim = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 2},
    ).json()

    time.sleep(1.2)

    # Cancel races after expiry -> expiry runs first, so cancel gets 409 and stock is 5 (not 7)
    res = client.post(
        f"/claims/{claim['id']}/cancel",
        json={"claimer_id": 3},
    )
    assert res.status_code == 409
    assert client.get("/listings").json()[0]["remaining"] == 5
    stats = client.get("/stats").json()
    assert stats["meals_recovered_from_no_shows"] == 2
    assert stats["meals_saved"] == 0


def test_concurrent_double_cancel_and_cancel_vs_verify(client):
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Paneer Rolls",
            "total": 4,
            "diet": "veg",
            "location": "Hall B",
            "allergens": ["dairy"],
            "expires_at": _future_iso(60),
        },
    ).json()

    # Case A: Two concurrent cancels on same reservation
    claim_a = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 2},
    ).json()
    barrier_a = threading.Barrier(2)

    def do_cancel(cid: int) -> int:
        with TestClient(app) as c:
            barrier_a.wait(timeout=5)
            return c.post(f"/claims/{cid}/cancel", json={"claimer_id": 3}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        s1 = pool.submit(do_cancel, claim_a["id"])
        s2 = pool.submit(do_cancel, claim_a["id"])
        assert sorted([s1.result(), s2.result()]) == [200, 409]

    assert client.get("/listings").json()[0]["remaining"] == 4

    # Case B: Cancel racing with verify
    claim_b = client.post(
        "/claims",
        json={"listing_id": listing["id"], "claimer_id": 3, "qty": 2},
    ).json()
    barrier_b = threading.Barrier(2)

    def race_cancel() -> int:
        with TestClient(app) as c:
            barrier_b.wait(timeout=5)
            return c.post(f"/claims/{claim_b['id']}/cancel", json={"claimer_id": 3}).status_code

    def race_verify() -> int:
        with TestClient(app) as c:
            barrier_b.wait(timeout=5)
            return c.post(
                "/claims/verify",
                json={"donor_id": 1, "pickup_code": claim_b["pickup_code"]},
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        fc = pool.submit(race_cancel)
        fv = pool.submit(race_verify)
        c_status, v_status = fc.result(), fv.result()

    assert sorted([c_status, v_status]) == [200, 409]
    remaining = client.get("/listings").json()[0]["remaining"]
    saved = client.get("/stats").json()["meals_saved"]
    if c_status == 200:
        assert remaining == 4
        assert saved == 0
    else:
        assert remaining == 2
        assert saved == 2


def test_legacy_db_migrates_to_support_cancelled_status(tmp_path):
    db_file = tmp_path / "legacy.db"
    conn = get_connection(str(db_file))
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );
            CREATE TABLE listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL REFERENCES users(id),
                food TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total > 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                diet TEXT NOT NULL,
                location TEXT NOT NULL,
                allergens TEXT DEFAULT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES (1, 'D1', 'donor'), (2, 'C1', 'claimer');
            INSERT INTO listings (id, donor_id, food, total, remaining, diet, location, allergens, expires_at)
            VALUES (1, 1, 'Thali', 5, 4, 'veg', 'Hall B', '[]', '2099-01-01T00:00:00.000000Z');
            INSERT INTO claims (id, listing_id, claimer_id, qty, pickup_code, status, created_at, hold_until)
            VALUES (1, 1, 2, 1, 'ABC123', 'reserved', '2026-01-01T00:00:00.000000Z', '2099-01-01T00:00:00.000000Z');
            """
        )
    finally:
        conn.close()

    # Running init_db migrates claims CHECK constraint safely
    init_db(str(db_file))

    conn2 = get_connection(str(db_file))
    try:
        conn2.execute("UPDATE claims SET status = 'cancelled' WHERE id = 1")
        row = conn2.execute("SELECT status FROM claims WHERE id = 1").fetchone()
        assert row["status"] == "cancelled"
    finally:
        conn2.close()


def test_exclude_nuts_hides_nut_variants_and_peanuts(client):
    nut_cases = [
        ("Cashew Pulao", ["cashews"]),
        ("Almond Kheer", ["almonds"]),
        ("Walnut Brownie", ["walnuts"]),
        ("Pistachio Barfi", ["pistachios"]),
        ("Peanut Poha", ["peanuts"]),
        ("Unknown Curry", None),
    ]
    for idx, (food, allergens) in enumerate(nut_cases):
        r = client.post(
            "/listings",
            json={
                "donor_id": 1,
                "food": food,
                "total": 5,
                "diet": "veg",
                "location": f"Hall {idx + 1}",
                "allergens": allergens,
                "allergens_unknown": allergens is None,
                "expires_at": _future_iso(90),
            },
        )
        assert r.status_code == 201

    safe = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Plain Idli",
            "total": 5,
            "diet": "veg",
            "location": "Main Canteen",
            "allergens": [],
            "allergens_unknown": False,
            "expires_at": _future_iso(90),
        },
    )
    assert safe.status_code == 201

    filtered = client.get("/listings", params={"exclude_allergens": "nuts"}).json()
    assert [item["food"] for item in filtered] == ["Plain Idli"]


def test_donor_dashboard_endpoint(client):
    # Donor 1 creates 2 listings; Donor 2 creates 1 listing
    l1 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Donor1 Thali",
            "total": 6,
            "diet": "veg",
            "location": "Hall B",
            "allergens": ["dairy"],
            "expires_at": _future_iso(120),
        },
    ).json()
    l2 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Donor1 Poha",
            "total": 4,
            "diet": "veg",
            "location": "Hall A",
            "allergens": [],
            "expires_at": _future_iso(60),
        },
    ).json()
    client.post(
        "/listings",
        json={
            "donor_id": 2,
            "food": "Donor2 Rice",
            "total": 10,
            "diet": "veg",
            "location": "Hall C",
            "allergens": [],
            "expires_at": _future_iso(90),
        },
    )

    # Reserve 2 on l1 (stays reserved), 4 on l2 (collect 4 -> l2 becomes sold_out), reserve & cancel 1 on l1
    c_reserved = client.post("/claims", json={"listing_id": l1["id"], "claimer_id": 3, "qty": 2}).json()
    c_cancel = client.post("/claims", json={"listing_id": l1["id"], "claimer_id": 4, "qty": 1}).json()
    client.post(f"/claims/{c_cancel['id']}/cancel", json={"claimer_id": 4})

    c_collect = client.post("/claims", json={"listing_id": l2["id"], "claimer_id": 3, "qty": 4}).json()
    client.post("/claims/verify", json={"donor_id": 1, "pickup_code": c_collect["pickup_code"]})

    dash = client.get("/donors/1/dashboard").json()
    assert dash["donor_id"] == 1
    assert dash["donor_name"] == "Donor One"
    assert dash["open_listings"] == 1
    assert dash["portions_reserved"] == 2
    assert dash["meals_collected"] == 4
    assert dash["portions_returned"] == 1
    assert len(dash["listings"]) == 2
    by_id = {item["id"]: item for item in dash["listings"]}
    assert by_id[l1["id"]]["status"] == "open"
    assert by_id[l2["id"]]["status"] == "sold_out"
    assert c_reserved["status"] == "reserved"

    # Non-donor and missing donor errors
    assert client.get("/donors/3/dashboard").status_code == 400
    assert client.get("/donors/999/dashboard").status_code == 404


def test_post_vada_pav_and_unusual_boxes_as_donor(client):
    # Parse and post "20 plates vada pav at Gate 2"
    p1 = client.post("/listings/parse", json={"text": "20 plates vada pav at Gate 2"}).json()
    assert p1["total"] == 20
    assert p1["location"] == "Gate 2"
    assert "vada pav" in p1["food"].lower()

    r1 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": p1["food"],
            "total": p1["total"],
            "diet": p1["diet"] or "veg",
            "location": p1["location"],
            "allergens": p1["allergens"],
            "allergens_unknown": p1["allergens_unknown"],
            "expires_at": _future_iso(120),
        },
    )
    assert r1.status_code == 201

    # Parse and post "15 boxes of something unusual"
    p2 = client.post("/listings/parse", json={"text": "15 boxes of something unusual"}).json()
    assert p2["total"] == 15
    assert p2["food"] is not None

    r2 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": p2["food"],
            "total": p2["total"],
            "diet": p2["diet"] or "veg",
            "location": p2["location"] or "Main Gate",
            "allergens": p2["allergens"],
            "allergens_unknown": p2["allergens_unknown"],
            "expires_at": _future_iso(90),
        },
    )
    assert r2.status_code == 201

    feed = client.get("/listings").json()
    foods = [item["food"].lower() for item in feed]
    assert any("vada pav" in f for f in foods)
    assert any("unusual" in f for f in foods)


def test_photo_upload_valid_resize_metadata_strip_and_listing_flow(client, tmp_path):
    # 1. Oversized-dimension JPEG (2000x1500) with EXIF Make + GPS metadata
    buf = io.BytesIO()
    src = Image.new("RGB", (2000, 1500), color=(210, 120, 40))
    exif = Image.Exif()
    exif[0x010F] = "TestCameraMaker"  # Make
    exif[0x8825] = {1: "N", 2: (19.0, 4.0, 0.0)}  # GPSInfo
    src.save(buf, format="JPEG", exif=exif.tobytes())
    buf.seek(0)

    up_jpg = client.post("/uploads/photo", files={"file": ("meal.jpg", buf.getvalue(), "image/jpeg")})
    assert up_jpg.status_code == 201
    photo_path = up_jpg.json()["photo_path"]
    assert re.match(r"^/uploads/[a-f0-9]{32}\.jpg$", photo_path)

    # Verify served file exists, is resized <= 1200px, and has zero EXIF metadata
    served = client.get(photo_path)
    assert served.status_code == 200
    saved_img = Image.open(io.BytesIO(served.content))
    assert max(saved_img.size) == 1200
    assert len(saved_img.getexif()) == 0

    # 2. Valid PNG and WebP uploads
    for fmt, ext, mime in [("PNG", "png", "image/png"), ("WEBP", "webp", "image/webp")]:
        b = io.BytesIO()
        Image.new("RGBA", (400, 300), color=(20, 140, 60, 255)).save(b, format=fmt)
        r = client.post("/uploads/photo", files={"file": (f"dish.{ext}", b.getvalue(), mime)})
        assert r.status_code == 201
        assert r.json()["photo_path"].endswith(f".{ext}")

    # 3. Listing with donor photo vs listing without photo
    with_photo = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Homemade Dal Khichdi",
            "total": 8,
            "diet": "veg",
            "location": "Andheri West",
            "allergens": [],
            "expires_at": _future_iso(120),
            "photo_path": photo_path,
        },
    )
    assert with_photo.status_code == 201
    assert with_photo.json()["photo_path"] == photo_path

    no_photo = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Plain Rice",
            "total": 5,
            "diet": "veg",
            "location": "Bandra West",
            "allergens": [],
            "expires_at": _future_iso(120),
        },
    )
    assert no_photo.status_code == 201
    assert no_photo.json()["photo_path"] is None

    feed = {item["food"]: item for item in client.get("/listings").json()}
    assert feed["Homemade Dal Khichdi"]["photo_path"] == photo_path
    assert feed["Plain Rice"]["photo_path"] is None


def test_photo_upload_invalid_oversized_and_missing(client):
    # Invalid: plain text disguised as JPG
    bad_txt = client.post("/uploads/photo", files={"file": ("not_an_image.jpg", b"hello world", "image/jpeg")})
    assert bad_txt.status_code == 400

    # Invalid: unsupported GIF format
    gif_buf = io.BytesIO()
    Image.new("RGB", (50, 50), color=(255, 0, 0)).save(gif_buf, format="GIF")
    bad_gif = client.post("/uploads/photo", files={"file": ("anim.gif", gif_buf.getvalue(), "image/gif")})
    assert bad_gif.status_code == 400

    # Empty file
    empty_res = client.post("/uploads/photo", files={"file": ("empty.jpg", b"", "image/jpeg")})
    assert empty_res.status_code == 400

    # Missing file field
    missing_res = client.post("/uploads/photo")
    assert missing_res.status_code == 422

    # Oversized (> 4 MB)
    too_big = b"\xff\xd8\xff" + (b"0" * (4 * 1024 * 1024 + 100))
    big_res = client.post("/uploads/photo", files={"file": ("huge.jpg", too_big, "image/jpeg")})
    assert big_res.status_code == 413

    # Listing rejects traversal/invalid photo_path
    bad_path = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Test",
            "total": 2,
            "diet": "veg",
            "location": "Borivali",
            "allergens": [],
            "expires_at": _future_iso(60),
            "photo_path": "/uploads/../../secret.txt",
        },
    )
    assert bad_path.status_code == 400


def test_legacy_db_migrates_listings_photo_path(tmp_path):
    db_file = tmp_path / "legacy_listings.db"
    conn = get_connection(str(db_file))
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );
            CREATE TABLE listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL REFERENCES users(id),
                food TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total > 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                diet TEXT NOT NULL,
                location TEXT NOT NULL,
                allergens TEXT DEFAULT NULL,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES (1, 'D1', 'donor');
            INSERT INTO listings (id, donor_id, food, total, remaining, diet, location, allergens, expires_at)
            VALUES (1, 1, 'Old Poha', 5, 5, 'veg', 'Malad West', '[]', '2099-01-01T00:00:00.000000Z');
            """
        )
    finally:
        conn.close()

    init_db(str(db_file))

    conn2 = get_connection(str(db_file))
    try:
        row = conn2.execute("SELECT food, photo_path FROM listings WHERE id = 1").fetchone()
        assert row["food"] == "Old Poha"
        assert row["photo_path"] is None
    finally:
        conn2.close()


def test_directions_and_whatsapp_share_links_in_frontend(client):
    js_res = client.get("/static/app.js")
    assert js_res.status_code == 200
    js = js_res.text
    assert "https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(" in js
    assert "https://wa.me/?text=${encodeURIComponent(" in js
    assert "window.location.href" in js
    assert "Get directions" in js
    assert '"Share"' in js
    # Share function must not reference pickup codes or donor/claimer names
    share_fn_start = js.index("function buildWhatsAppShareUrl")
    share_fn_end = js.index("function formatIstShort")
    share_fn_body = js[share_fn_start:share_fn_end]
    assert "pickup_code" not in share_fn_body
    assert "donor_name" not in share_fn_body
    assert "claimer_name" not in share_fn_body


def test_app_js_card_builders_execute_without_reference_errors():
    import shutil
    import subprocess

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not available")

    script = r"""
const fs = require("fs");
const vm = require("vm");

function makeClassList() {
  const set = new Set();
  return {
    add: (...xs) => xs.forEach((x) => set.add(x)),
    remove: (...xs) => xs.forEach((x) => set.delete(x)),
    toggle: (x, force) => (force === undefined ? (set.has(x) ? set.delete(x) : set.add(x)) : (force ? set.add(x) : set.delete(x))),
    contains: (x) => set.has(x),
  };
}

function makeEl(tag = "div") {
  const el = {
    tagName: tag.toUpperCase(),
    children: [],
    dataset: {},
    style: { setProperty: () => {} },
    className: "",
    classList: makeClassList(),
    attributes: {},
    textContent: "",
    _innerHTML: "",
    value: "",
    src: "",
    alt: "",
    href: "",
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return this.attributes[k] ?? null; },
    removeAttribute(k) { delete this.attributes[k]; },
    addEventListener() {},
    focus() {},
    appendChild(child) { this.children.push(child); return child; },
    append(...kids) { kids.forEach((k) => this.appendChild(k)); },
    insertBefore(node, ref) { this.children.push(node); return node; },
    remove() {},
    querySelector(sel) {
      const cls = sel.startsWith(".") ? sel.slice(1) : null;
      const walk = (n) => {
        for (const c of n.children || []) {
          if (cls && ((c.className || "").split(/\s+/).includes(cls))) return c;
          const nested = walk(c);
          if (nested) return nested;
        }
        return null;
      };
      const found = walk(this);
      return found || makeEl();
    },
    querySelectorAll(sel) {
      if (sel === ".listing-meta > span") {
        const meta = this.querySelector(".listing-meta");
        return meta.children.length ? meta.children : [makeEl("span"), makeEl("span"), makeEl("span")];
      }
      return [];
    },
  };
  Object.defineProperty(el, "innerHTML", {
    get() { return this._innerHTML; },
    set(val) {
      this._innerHTML = String(val);
      if (this._innerHTML.includes("portions-left-text")) {
        const left = makeEl("span"); left.className = "portions-left-text";
        const tot = makeEl("span"); tot.className = "portions-total-text";
        const fill = makeEl("div"); fill.className = "portions-fill";
        this.children.push(left, tot, fill);
      }
      if (this._innerHTML.includes("confirm-cancel-yes")) {
        const y = makeEl("button"); y.className = "confirm-cancel-yes";
        const n = makeEl("button"); n.className = "confirm-cancel-no";
        this.children.push(y, n);
      }
      if (this._innerHTML.includes("coupon-stub-note")) {
        const sn = makeEl("span"); sn.className = "coupon-stub-note";
        this.children.push(sn);
      }
    },
  });
  return el;
}

const sandbox = {
  console,
  URL,
  URLSearchParams,
  localStorage: { getItem: () => null, setItem: () => {} },
  fetch: async () => ({ ok: true, headers: { get: () => "application/json" }, json: async () => [] }),
  setInterval: () => 1,
  setTimeout: () => 1,
  requestAnimationFrame: () => 1,
  ResizeObserver: class { observe() {} },
  IntersectionObserver: class { observe() {} },
  window: {
    matchMedia: () => ({ matches: false }),
    location: { href: "http://127.0.0.1:8000/" },
    history: { pushState: () => {}, back: () => {} },
    scrollTo: () => {},
    addEventListener: () => {},
    scrollY: 0,
  },
  document: (() => {
    const byId = {};
    return {
      body: makeEl("body"),
      getElementById: (id) => (byId[id] || (byId[id] = makeEl())),
      querySelector: () => makeEl(),
      querySelectorAll: () => [],
      addEventListener: () => {},
      createElement: (tag) => makeEl(tag),
    };
  })(),
};
sandbox.window.document = sandbox.document;
vm.createContext(sandbox);
const code = fs.readFileSync(String.raw`D:\16 Dec hackathon\app\static\app.js`, "utf8");
vm.runInContext(code, sandbox);

const item = {
  id: 1,
  donor_id: 1,
  donor_name: "Spice Garden",
  food: "Vegetable Biryani",
  total: 10,
  remaining: 6,
  diet: "veg",
  location: "Bandra West",
  allergens: ["cashews"],
  allergens_unknown: false,
  expires_at: new Date(Date.now() + 3600 * 1000).toISOString(),
  photo_path: null,
};

const card = sandbox.buildFoodCard(item, 0, "all");
sandbox.updateFoodCard(card, { ...item, remaining: 4 });
sandbox.updateFoodCard(card, { ...item, remaining: 3, photo_path: "/uploads/0123456789abcdef0123456789abcdef.jpg" });

const claim = {
  id: 10,
  listing_id: 1,
  claimer_id: 3,
  qty: 2,
  pickup_code: "ABC123",
  status: "reserved",
  created_at: new Date().toISOString(),
  hold_until: new Date(Date.now() + 600 * 1000).toISOString(),
  food: "Vegetable Biryani",
  location: "Bandra West",
  donor_id: 1,
  donor_name: "Spice Garden",
  feedback_rating: null,
  feedback_comment: null,
};
const coupon = sandbox.buildCouponCard(claim);
sandbox.updateCouponCard(coupon, claim);
sandbox.updateCouponCard(coupon, { ...claim, status: "collected" });
sandbox.updateCouponCard(coupon, { ...claim, status: "collected", feedback_rating: 5, feedback_comment: "Fresh <tag>" });

sandbox.handleDietSwitchChange("veg", true);
if (vm.runInContext("state.dietFilter", sandbox) !== "veg") throw new Error("Expected veg dietFilter");
sandbox.handleDietSwitchChange("non-veg", true);
if (vm.runInContext("state.dietFilter", sandbox) !== "non-veg") throw new Error("Expected non-veg dietFilter");
sandbox.handleDietSwitchChange("non-veg", false);
if (vm.runInContext("state.dietFilter", sandbox) !== "") throw new Error("Expected cleared dietFilter");

sandbox.populateProfileView(
  {
    listingsEl: makeEl(),
    listedEl: makeEl(),
    givenEl: makeEl(),
    ratingEl: makeEl(),
    countEl: makeEl(),
    commentsEmpty: makeEl(),
    commentsList: makeEl(),
  },
  {
    donor_id: 1,
    donor_name: "Spice Garden",
    listings_posted: 3,
    meals_listed: 30,
    meals_given: 12,
    average_rating: 4.5,
    rating_count: 2,
    recent_comments: [{ id: 1, food: "Thali", rating: 5, comment: "Great!", created_at: new Date().toISOString() }],
  }
);

vm.runInContext(`
  state.listings = [{
    id: 55,
    donor_id: 1,
    donor_name: "Spice Garden",
    donor_average_rating: 4.5,
    donor_rating_count: 2,
    food: "Home-Style Veg Thali",
    total: 10,
    remaining: 5,
    diet: "veg",
    location: "Bandra West",
    allergens: ["dairy"],
    allergens_unknown: false,
    expires_at: new Date(Date.now() + 3600 * 1000).toISOString(),
    photo_path: null,
    included_items: ["3 roti", "dal", "rice"],
    is_expired: false,
  }];
  openFoodDetail(55);
  els.detailQtyInput.value = "3";
  syncFoodDetailOverlay({ ...state.listings[0], remaining: 4 }, { preserveQty: true });
  if (els.detailQtyInput.value !== "3") throw new Error("Expected detailQtyInput to keep 3 across refresh");
  syncFoodDetailOverlay({ ...state.listings[0], remaining: 0 }, { preserveQty: true });
  if (!els.detailReserveBtn.disabled) throw new Error("Expected sold-out listing to disable detail Reserve");
  syncFoodDetailOverlay({ ...state.listings[0], is_expired: true }, { preserveQty: true });
  if (!els.detailReserveBtn.disabled) throw new Error("Expected expired listing to disable detail Reserve");
  closeFoodDetail();

  addPostIncludedItemsFromInput("3 roti, paneer sabzi");
  if (!hasDairyTriggerInItems(state.postIncludedItems)) throw new Error("Expected paneer to trigger dairy prompt");
  toggleThaliSuggestion("curd");
  if (!state.postIncludedItems.includes("curd")) throw new Error("Expected curd chip toggle to add curd");
  toggleThaliSuggestion("curd");
  if (state.postIncludedItems.includes("curd")) throw new Error("Expected second toggle to remove curd");

  const expectedMatches = [
    ["wada pav", "veg", "/static/images/vada-pav.jpg"],
    ["pavbhaji", "veg", "/static/images/pav-bhaji.jpg"],
    ["masala dosai", "veg", "/static/images/dosa.jpg"],
    ["idly sambhar", "veg", "/static/images/idli.jpg"],
    ["kanda pohe", "veg", "/static/images/poha.jpg"],
    ["uppuma", "veg", "/static/images/upma.jpg"],
    ["chhole bhature", "veg", "/static/images/chole-bhature.jpg"],
    ["rajma chawal", "veg", "/static/images/rajma-chawal.jpg"],
    ["daal rice", "veg", "/static/images/dal-rice.jpg"],
    ["veg pulav", "veg", "/static/images/pulao.jpg"],
    ["aalu paratha", "veg", "/static/images/aloo-paratha.jpg"],
    ["missal pav", "veg", "/static/images/misal-pav.jpg"],
    ["khaman dhokla", "veg", "/static/images/dhokla.jpg"],
    ["gulabjamun", "veg", "/static/images/gulab-jamun.jpg"],
    ["chicken curry", "non-veg", "/static/images/chicken-curry.jpg"],
    ["chicken curry", "veg", "/static/images/fallback.jpg"],
  ];
  for (const [name, diet, expectedSrc] of expectedMatches) {
    const matched = matchFoodPhoto(name, diet);
    if (matched.src !== expectedSrc) {
      throw new Error("Photo mismatch for " + name + " (" + diet + "): got " + matched.src + ", want " + expectedSrc);
    }
  }
`, sandbox);
"""
    res = subprocess.run([node_bin, "-e", script], capture_output=True, text=True)
    assert res.returncode == 0, f"Node check failed:\n{res.stderr}"


def test_diet_veg_includes_vegan_and_frontend_switches(client):
    for food, diet, allergens in [
        ("Paneer Tikka", "veg", ["dairy"]),
        ("Vegan Lentil Bowl", "vegan", []),
        ("Chicken Biryani", "non-veg", []),
    ]:
        r = client.post(
            "/listings",
            json={
                "donor_id": 1,
                "food": food,
                "total": 5,
                "diet": diet,
                "location": "Andheri West",
                "allergens": allergens,
                "expires_at": _future_iso(120),
            },
        )
        assert r.status_code == 201

    # Veg includes both veg and vegan
    veg_items = [item["food"] for item in client.get("/listings", params={"diet": "veg"}).json()]
    assert sorted(veg_items) == ["Paneer Tikka", "Vegan Lentil Bowl"]

    # Veg + exclude dairy hides Paneer Tikka, leaves Vegan Lentil Bowl
    veg_no_dairy = [
        item["food"]
        for item in client.get("/listings", params={"diet": "veg", "exclude_allergens": "dairy"}).json()
    ]
    assert veg_no_dairy == ["Vegan Lentil Bowl"]

    # Non-veg returns only non-veg
    non_veg_items = [item["food"] for item in client.get("/listings", params={"diet": "non-veg"}).json()]
    assert non_veg_items == ["Chicken Biryani"]

    # No diet filter returns everything
    all_items = [item["food"] for item in client.get("/listings").json()]
    assert sorted(all_items) == ["Chicken Biryani", "Paneer Tikka", "Vegan Lentil Bowl"]

    # Verify sliding switches in HTML (and old dropdown removed)
    html = client.get("/").text
    assert 'id="switch-veg"' in html
    assert 'id="switch-nonveg"' in html
    assert 'id="filter-diet"' not in html


def test_feedback_submission_rules_and_once_only(client):
    listing = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Dal Khichdi Boxes",
            "total": 6,
            "diet": "veg",
            "location": "Bandra West",
            "allergens": [],
            "expires_at": _future_iso(120),
        },
    ).json()

    c1 = client.post("/claims", json={"listing_id": listing["id"], "claimer_id": 3, "qty": 2}).json()
    c_cancel = client.post("/claims", json={"listing_id": listing["id"], "claimer_id": 3, "qty": 1}).json()
    client.post(f"/claims/{c_cancel['id']}/cancel", json={"claimer_id": 3})

    # Cannot rate while still reserved or after cancel
    assert client.post(f"/claims/{c1['id']}/feedback", json={"claimer_id": 3, "rating": 5}).status_code == 409
    assert client.post(f"/claims/{c_cancel['id']}/feedback", json={"claimer_id": 3, "rating": 4}).status_code == 409

    # Verify c1 -> collected
    verified = client.post("/claims/verify", json={"donor_id": 1, "pickup_code": c1["pickup_code"]})
    assert verified.status_code == 200
    assert verified.json()["status"] == "collected"

    # Wrong claimer cannot submit feedback
    wrong_claimer = client.post(
        f"/claims/{c1['id']}/feedback",
        json={"claimer_id": 4, "rating": 5, "comment": "Not mine"},
    )
    assert wrong_claimer.status_code == 403

    # Out-of-range rating rejected
    assert client.post(f"/claims/{c1['id']}/feedback", json={"claimer_id": 3, "rating": 0}).status_code == 422
    assert client.post(f"/claims/{c1['id']}/feedback", json={"claimer_id": 3, "rating": 6}).status_code == 422

    # Valid feedback accepted once
    fb_res = client.post(
        f"/claims/{c1['id']}/feedback",
        json={"claimer_id": 3, "rating": 5, "comment": "  Warm & fresh <script>alert(1)</script>  "},
    )
    assert fb_res.status_code == 201
    fb = fb_res.json()
    assert fb["rating"] == 5
    assert fb["comment"] == "Warm & fresh <script>alert(1)</script>"
    assert fb["created_at"].endswith("+05:30")

    # Duplicate rating on the same claim rejected
    dup_res = client.post(
        f"/claims/{c1['id']}/feedback",
        json={"claimer_id": 3, "rating": 4, "comment": "Second attempt"},
    )
    assert dup_res.status_code == 409

    # Claim stays visible under My reservations (/claims?claimer_id=3) with feedback
    my_claims = client.get("/claims", params={"claimer_id": 3}).json()
    collected_row = next(c for c in my_claims if c["id"] == c1["id"])
    assert collected_row["status"] == "collected"
    assert collected_row["feedback_rating"] == 5
    assert collected_row["feedback_comment"] == "Warm & fresh <script>alert(1)</script>"


def test_donor_profile_dashboard_parity_and_privacy(client):
    l1 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Veg Thalis",
            "total": 10,
            "diet": "veg",
            "location": "Kandivali West",
            "allergens": ["dairy"],
            "expires_at": _future_iso(120),
        },
    ).json()
    l2 = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Poha Bowls",
            "total": 5,
            "diet": "veg",
            "location": "Borivali West",
            "allergens": [],
            "expires_at": _future_iso(90),
        },
    ).json()

    # Claimer 3 collects 4 from l1 and rates 5 with a comment
    c1 = client.post("/claims", json={"listing_id": l1["id"], "claimer_id": 3, "qty": 4}).json()
    client.post("/claims/verify", json={"donor_id": 1, "pickup_code": c1["pickup_code"]})
    client.post(f"/claims/{c1['id']}/feedback", json={"claimer_id": 3, "rating": 5, "comment": "Clean packaging!"})

    # Claimer 4 collects 2 from l2 and rates 4 without a comment
    c2 = client.post("/claims", json={"listing_id": l2["id"], "claimer_id": 4, "qty": 2}).json()
    client.post("/claims/verify", json={"donor_id": 1, "pickup_code": c2["pickup_code"]})
    client.post(f"/claims/{c2['id']}/feedback", json={"claimer_id": 4, "rating": 4})

    # Claimer 3 reserves 3 on l1 (not collected -> must NOT count toward meals_given)
    c_reserved = client.post("/claims", json={"listing_id": l1["id"], "claimer_id": 3, "qty": 3}).json()

    prof_res = client.get("/donors/1/profile")
    assert prof_res.status_code == 200
    prof = prof_res.json()
    assert prof["donor_id"] == 1
    assert prof["donor_name"] == "Donor One"
    assert prof["listings_posted"] == 2
    assert prof["meals_listed"] == 15
    assert prof["meals_given"] == 6
    assert prof["average_rating"] == 4.5
    assert prof["rating_count"] == 2
    assert len(prof["recent_comments"]) == 1
    assert prof["recent_comments"][0]["food"] == "Veg Thalis"
    assert prof["recent_comments"][0]["rating"] == 5
    assert prof["recent_comments"][0]["comment"] == "Clean packaging!"

    # Privacy checks: no pickup codes, claimer names/ids, or phone numbers anywhere in profile
    prof_text = prof_res.text
    for secret in (c1["pickup_code"], c2["pickup_code"], c_reserved["pickup_code"], "Claimer One", "Claimer Two", "phone"):
        assert secret not in prof_text

    # Donor dashboard exposes the identical profile summary
    dash = client.get("/donors/1/dashboard").json()
    assert dash["profile"] == prof

    # Non-donor and missing donor errors
    assert client.get("/donors/3/profile").status_code == 400
    assert client.get("/donors/999/profile").status_code == 404


def test_legacy_db_migrates_without_losing_data_and_adds_feedback(tmp_path):
    db_file = tmp_path / "legacy_pre_feedback.db"
    conn = get_connection(str(db_file))
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );
            CREATE TABLE listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL REFERENCES users(id),
                food TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total > 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                diet TEXT NOT NULL,
                location TEXT NOT NULL,
                allergens TEXT DEFAULT NULL,
                expires_at TEXT NOT NULL,
                photo_path TEXT DEFAULT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES (1, 'Legacy Donor', 'donor'), (2, 'Legacy Claimer', 'claimer');
            INSERT INTO listings (id, donor_id, food, total, remaining, diet, location, allergens, expires_at)
            VALUES (1, 1, 'Legacy Idli', 5, 3, 'veg', 'Malad West', '[]', '2099-01-01T00:00:00.000000Z');
            INSERT INTO claims (id, listing_id, claimer_id, qty, pickup_code, status, created_at, hold_until)
            VALUES (1, 1, 2, 2, 'LEG123', 'collected', '2026-01-01T00:00:00.000000Z', '2099-01-01T00:00:00.000000Z');
            """
        )
    finally:
        conn.close()

    init_db(str(db_file))

    conn2 = get_connection(str(db_file))
    try:
        listing_row = conn2.execute("SELECT food, remaining FROM listings WHERE id = 1").fetchone()
        claim_row = conn2.execute("SELECT pickup_code, status FROM claims WHERE id = 1").fetchone()
        assert listing_row["food"] == "Legacy Idli"
        assert listing_row["remaining"] == 3
        assert claim_row["pickup_code"] == "LEG123"
        assert claim_row["status"] == "collected"

        conn2.execute(
            """
            INSERT INTO feedback (claim_id, listing_id, donor_id, claimer_id, rating, comment, created_at)
            VALUES (1, 1, 1, 2, 5, 'Preserved data works!', '2026-01-01T01:00:00.000000Z')
            """
        )
        fb_row = conn2.execute("SELECT rating, comment FROM feedback WHERE claim_id = 1").fetchone()
        assert fb_row["rating"] == 5
        assert fb_row["comment"] == "Preserved data works!"
    finally:
        conn2.close()


def test_included_items_listing_and_detail_endpoint(client):
    items = ["3 roti", "paneer sabzi", "dal", "rice", "pickle", "onion", "gulab jamun"]
    with_items = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Deluxe Veg Thali",
            "total": 4,
            "diet": "veg",
            "location": "Bandra West",
            "allergens": ["dairy", "gluten"],
            "expires_at": _future_iso(120),
            "included_items": items,
        },
    )
    assert with_items.status_code == 201
    created = with_items.json()
    assert created["included_items"] == items
    assert created["donor_average_rating"] is None
    assert created["donor_rating_count"] == 0

    without_items = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Plain Rice Box",
            "total": 3,
            "diet": "veg",
            "location": "Andheri West",
            "allergens": [],
            "expires_at": _future_iso(120),
        },
    ).json()
    assert without_items["included_items"] == []

    # Claimer reserves and collects one portion, then rates donor -> detail shows rating
    c1 = client.post("/claims", json={"listing_id": created["id"], "claimer_id": 3, "qty": 1}).json()
    client.post("/claims/verify", json={"donor_id": 1, "pickup_code": c1["pickup_code"]})
    client.post(f"/claims/{c1['id']}/feedback", json={"claimer_id": 3, "rating": 5, "comment": "Nice"})

    detail = client.get(f"/listings/{created['id']}").json()
    assert detail["included_items"] == items
    assert detail["remaining"] == 3
    assert detail["donor_average_rating"] == 5.0
    assert detail["donor_rating_count"] == 1
    assert detail["is_expired"] is False

    # Sell out remaining 3 portions -> removed from active feed, still inspectable via /listings/{id} with remaining=0
    client.post("/claims", json={"listing_id": created["id"], "claimer_id": 4, "qty": 3})
    assert all(x["id"] != created["id"] for x in client.get("/listings").json())
    sold_out_detail = client.get(f"/listings/{created['id']}").json()
    assert sold_out_detail["remaining"] == 0
    assert sold_out_detail["is_expired"] is False


def test_parser_never_invents_included_items_and_extracts_written_ones(client, monkeypatch):
    # 1. Regex fallback extracts explicitly written items in parentheses / with-clause
    r_written = client.post(
        "/listings/parse",
        json={"text": "20 veg thalis (3 roti, paneer sabzi, dal, rice, pickle) at Bandra West till 11:30 pm"},
    )
    assert r_written.status_code == 200
    d_written = r_written.json()
    assert d_written["included_items"] == ["3 roti", "paneer sabzi", "dal", "rice", "pickle"]

    # 2. Regex fallback returns [] when no contents are written
    r_plain = client.post("/listings/parse", json={"text": "40 veg thalis at Hall B"})
    assert r_plain.status_code == 200
    assert r_plain.json()["included_items"] == []

    # 3. Even if an LLM hallucinates items not in the message, server strips them
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    class HallucinatingGroqResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"food": "Veg Thalis", "total": 40, "diet": "veg", '
                                '"location": "Hall B", "expires_at": "2099-12-16T16:00:00+05:30", '
                                '"allergens": ["dairy", "gluten"], '
                                '"included_items": ["roti", "dal", "rice", "papad"]}'
                            )
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: HallucinatingGroqResp())
    parsed_no_invent = client.post(
        "/listings/parse",
        json={"text": "40 veg thalis at Hall B, good till 4 pm"},
    ).json()
    assert parsed_no_invent["source"] == "groq"
    assert parsed_no_invent["included_items"] == []

    # 4. Items genuinely written in the message ARE kept
    parsed_written_llm = client.post(
        "/listings/parse",
        json={"text": "40 veg thalis with roti, dal and rice at Hall B, good till 4 pm"},
    ).json()
    assert parsed_written_llm["included_items"] == ["roti", "dal", "rice"]


def test_legacy_db_migrates_listings_included_items_preserving_data(tmp_path):
    db_file = tmp_path / "legacy_pre_included.db"
    conn = get_connection(str(db_file))
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );
            CREATE TABLE listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL REFERENCES users(id),
                food TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total > 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                diet TEXT NOT NULL,
                location TEXT NOT NULL,
                allergens TEXT DEFAULT NULL,
                expires_at TEXT NOT NULL,
                photo_path TEXT DEFAULT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            CREATE TABLE feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id INTEGER NOT NULL UNIQUE REFERENCES claims(id),
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                donor_id INTEGER NOT NULL REFERENCES users(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                comment TEXT DEFAULT NULL,
                created_at TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES (1, 'Donor Keep', 'donor');
            INSERT INTO listings (id, donor_id, food, total, remaining, diet, location, allergens, expires_at)
            VALUES (1, 1, 'Preserved Sabzi', 7, 5, 'veg', 'Bandra West', '[]', '2099-01-01T00:00:00.000000Z');
            """
        )
    finally:
        conn.close()

    init_db(str(db_file))

    conn2 = get_connection(str(db_file))
    try:
        row = conn2.execute("SELECT food, remaining, included_items FROM listings WHERE id = 1").fetchone()
        assert row["food"] == "Preserved Sabzi"
        assert row["remaining"] == 5
        assert row["included_items"] is None
    finally:
        conn2.close()


def test_frontend_includes_thali_suggestions_dairy_prompt_and_detail_overlay(client):
    html = client.get("/").text
    assert 'id="thali-suggestions-wrap"' in html
    for item in ("roti", "sabzi", "dal", "rice", "pickle", "onion", "papad", "salad", "sweet", "curd"):
        assert f'data-item="{item}"' in html
    assert 'id="dairy-allergen-prompt"' in html
    assert 'id="food-detail-overlay"' in html
    assert 'id="detail-close-btn"' in html
    assert "Contents not listed by donor" in html

    js = client.get("/static/app.js").text
    assert "handleDetailReserve" in js
    assert "pushState" in js
    assert "popstate" in js
    assert "hasDairyTriggerInItems" in js


def test_nutrition_estimation_ai_fallback_and_validation(client, monkeypatch):
    # 1. Too little information -> unavailable immediately
    vague = client.post("/listings/estimate-nutrition", json={"food": "food", "included_items": []})
    assert vague.status_code == 200
    assert vague.json()["available"] is False
    assert vague.json()["calories"] is None

    # 2. No API key -> unavailable without error
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    no_key = client.post(
        "/listings/estimate-nutrition",
        json={"food": "Veg Thali", "diet": "veg", "included_items": ["3 roti", "dal", "rice"]},
    )
    assert no_key.status_code == 200
    assert no_key.json()["available"] is False
    assert no_key.json()["source"] == "unavailable"

    # 3. Groq returns realistic estimates -> available=True
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")

    class GoodNutResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"available": true, "calories": 650, "protein_g": 19.5, "carbs_g": 88, "fat_g": 21}'
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: GoodNutResp())
    ok = client.post(
        "/listings/estimate-nutrition",
        json={"food": "Veg Thali", "diet": "veg", "included_items": ["3 roti", "dal", "rice"]},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["available"] is True
    assert data["source"] == "groq"
    assert data["calories"] == 650
    assert data["protein_g"] == 19.5
    assert data["carbs_g"] == 88.0
    assert data["fat_g"] == 21.0

    # 4. Unrealistic AI output (calories=99999) is rejected -> unavailable
    class BadNutResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"available": true, "calories": 99999, "protein_g": 20, "carbs_g": 50, "fat_g": 10}'
                        }
                    }
                ]
            }

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: BadNutResp())
    bad = client.post("/listings/estimate-nutrition", json={"food": "Veg Thali", "included_items": ["dal"]})
    assert bad.status_code == 200
    assert bad.json()["available"] is False
    assert bad.json()["calories"] is None


def test_listing_nutrition_persistence_source_labels_and_bounds(client):
    # Reject negative or unrealistic values
    for bad_payload in [
        {"calories": -5},
        {"calories": 5000},
        {"protein_g": -1},
        {"protein_g": 300},
        {"carbs_g": 500},
        {"fat_g": 250},
    ]:
        res = client.post(
            "/listings",
            json={
                "donor_id": 1,
                "food": "Test Dish",
                "total": 4,
                "diet": "veg",
                "location": "Bandra West",
                "allergens": [],
                "expires_at": _future_iso(60),
                **bad_payload,
            },
        )
        assert res.status_code == 422

    # AI-sourced nutrition
    ai_res = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "AI Thali",
            "total": 5,
            "diet": "veg",
            "location": "Andheri West",
            "allergens": [],
            "expires_at": _future_iso(90),
            "calories": 620,
            "protein_g": 18.0,
            "carbs_g": 85.0,
            "fat_g": 20.0,
            "nutrition_source": "ai",
        },
    )
    assert ai_res.status_code == 201
    assert ai_res.json()["nutrition_source"] == "ai"
    assert ai_res.json()["calories"] == 620

    # Donor-edited nutrition
    donor_res = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Custom Poha",
            "total": 5,
            "diet": "veg",
            "location": "Malad West",
            "allergens": [],
            "expires_at": _future_iso(90),
            "calories": 320,
            "protein_g": 7.5,
            "carbs_g": 52.0,
            "fat_g": 8.0,
            "nutrition_source": "donor",
        },
    )
    assert donor_res.status_code == 201
    assert donor_res.json()["nutrition_source"] == "donor"

    # Optional nutrition omitted -> None
    plain_res = client.post(
        "/listings",
        json={
            "donor_id": 1,
            "food": "Simple Rice",
            "total": 5,
            "diet": "veg",
            "location": "Borivali West",
            "allergens": [],
            "expires_at": _future_iso(90),
        },
    )
    assert plain_res.status_code == 201
    assert plain_res.json()["calories"] is None
    assert plain_res.json()["nutrition_source"] is None


def test_legacy_db_migrates_listings_nutrition_preserving_data(tmp_path):
    db_file = tmp_path / "legacy_pre_nutrition.db"
    conn = get_connection(str(db_file))
    try:
        conn.executescript(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );
            CREATE TABLE listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                donor_id INTEGER NOT NULL REFERENCES users(id),
                food TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total > 0),
                remaining INTEGER NOT NULL CHECK(remaining >= 0),
                diet TEXT NOT NULL,
                location TEXT NOT NULL,
                allergens TEXT DEFAULT NULL,
                expires_at TEXT NOT NULL,
                photo_path TEXT DEFAULT NULL,
                included_items TEXT DEFAULT NULL
            );
            CREATE TABLE claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES (1, 'Donor Keep', 'donor');
            INSERT INTO listings (id, donor_id, food, total, remaining, diet, location, allergens, expires_at)
            VALUES (1, 1, 'Preserved Upma', 4, 4, 'veg', 'Bandra West', '[]', '2099-01-01T00:00:00.000000Z');
            """
        )
    finally:
        conn.close()

    init_db(str(db_file))

    conn2 = get_connection(str(db_file))
    try:
        row = conn2.execute(
            "SELECT food, calories, protein_g, carbs_g, fat_g, nutrition_source FROM listings WHERE id = 1"
        ).fetchone()
        assert row["food"] == "Preserved Upma"
        assert row["calories"] is None
        assert row["nutrition_source"] is None
    finally:
        conn2.close()


def test_frontend_nutrition_ui_and_labels(client):
    html = client.get("/").text
    assert 'id="estimate-nutrition-btn"' in html
    assert 'id="post-calories"' in html
    assert 'id="post-protein"' in html
    assert 'id="post-carbs"' in html
    assert 'id="post-fat"' in html
    assert 'placeholder="0"' not in html
    assert "Nutrition not available" in html

    js = client.get("/static/app.js").text
    assert "Approximate, per portion. AI estimate." in js
    assert "Entered by donor" in js
    assert "/listings/estimate-nutrition" in js


def test_vercel_deployment_config_and_demo_mode(client, monkeypatch):
    from pathlib import Path
    from app.db import get_db_path, is_vercel
    from main import app as root_app

    assert root_app is app
    assert client.get("/config").json() == {"demo_mode": False}
    assert "Demo version: data may reset." in client.get("/").text

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("SECONDSERVE_DB_PATH", raising=False)
    assert is_vercel() is True
    assert get_db_path() == "/tmp/secondserve.db"
    assert client.get("/config").json() == {"demo_mode": True}

    root_dir = Path(__file__).resolve().parent.parent
    assert 'entrypoint = "app.main:app"' in (root_dir / "pyproject.toml").read_text(encoding="utf-8")
    vercelignore = (root_dir / ".vercelignore").read_text(encoding="utf-8")
    for ignored in (".env", "venv/", "*.db"):
        assert ignored in vercelignore
