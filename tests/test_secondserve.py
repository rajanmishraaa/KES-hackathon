import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_db, to_utc_str, transaction
from app.main import app
from seed import seed_database


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_secondserve.db"
    monkeypatch.setenv("SECONDSERVE_DB_PATH", str(db_file))
    monkeypatch.setenv("HOLD_SECONDS", "900")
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


def test_create_and_filter_listings_ist_display(client):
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

    # Sorted by expiry ascending (Tofu Salad expires sooner)
    feed = client.get("/listings").json()
    assert [item["food"] for item in feed] == ["Tofu Salad", "Veg Pulao"]

    # Filter by diet
    vegan_feed = client.get("/listings", params={"diet": "vegan"}).json()
    assert [item["food"] for item in vegan_feed] == ["Tofu Salad"]

    # Exclude allergens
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


def test_seed_creates_expected_records(tmp_path):
    db_file = tmp_path / "seed_test.db"
    seed_database(str(db_file))
    conn = get_connection(str(db_file))
    try:
        donors = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'donor'").fetchone()[0]
        claimers = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'claimer'").fetchone()[0]
        listings = conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
        now_str = to_utc_str(datetime.now(timezone.utc))
        future_listings = conn.execute(
            "SELECT COUNT(*) FROM listings WHERE expires_at > ?", (now_str,)
        ).fetchone()[0]
        assert donors == 2
        assert claimers == 2
        assert listings == 5
        assert future_listings == 5
    finally:
        conn.close()
