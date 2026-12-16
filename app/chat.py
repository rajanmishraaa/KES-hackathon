import os
from typing import Any

import httpx

from app.db import (
    decode_allergens,
    expire_holds,
    get_connection,
    get_hold_seconds,
    to_ist_str,
    to_utc_str,
    transaction,
    utc_now,
)
from app.parser import format_api_error
from app.schemas import ChatMessage, ChatResponse

DEFAULT_GROQ_CHAT_MODEL = "openai/gpt-oss-120b"
CHAT_TIMEOUT_SECONDS = 12.0


def _load_live_context() -> tuple[list[dict[str, Any]], int, int]:
    now = utc_now()
    now_str = to_utc_str(now)
    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        rows = conn.execute(
            """
            SELECT l.food, l.remaining, l.total, l.diet, l.location, l.allergens, l.expires_at, u.name AS donor_name
            FROM listings l
            JOIN users u ON u.id = l.donor_id
            WHERE l.remaining > 0 AND l.expires_at > ?
            ORDER BY l.expires_at ASC
            """,
            (now_str,),
        ).fetchall()

        listings: list[dict[str, Any]] = []
        for r in rows:
            decoded = decode_allergens(r["allergens"])
            allergen_str = "unknown" if decoded is None else (", ".join(decoded) if decoded else "none")
            listings.append(
                {
                    "food": r["food"],
                    "remaining": r["remaining"],
                    "total": r["total"],
                    "diet": r["diet"],
                    "location": r["location"],
                    "allergens": allergen_str,
                    "expires_at_ist": to_ist_str(r["expires_at"]),
                    "donor": r["donor_name"],
                }
            )

        meals_saved = conn.execute(
            "SELECT COALESCE(SUM(qty), 0) AS total FROM claims WHERE status = 'collected'"
        ).fetchone()["total"]
        meals_recovered = conn.execute(
            "SELECT COALESCE(SUM(qty), 0) AS total FROM claims WHERE status = 'expired'"
        ).fetchone()["total"]
        return listings, meals_saved, meals_recovered
    finally:
        conn.close()


def _fallback_chat_reply(listings: list[dict[str, Any]], meals_saved: int, reason: str) -> str:
    if not listings:
        return (
            f"{reason} Right now there are no active surplus food listings on the board. "
            f"Total meals saved so far: {meals_saved}."
        )
    lines = [f"{reason} Currently available listings:"]
    for item in listings[:5]:
        lines.append(
            f"- {item['food']} ({item['remaining']} left, {item['diet']}) at {item['location']} "
            f"[allergens: {item['allergens']}]"
        )
    return "\n".join(lines)


def answer_chat(message: str, history: list[ChatMessage]) -> ChatResponse:
    model = os.environ.get("GROQ_CHAT_MODEL", DEFAULT_GROQ_CHAT_MODEL).strip() or DEFAULT_GROQ_CHAT_MODEL
    api_key = os.environ.get("GROQ_API_KEY", "").strip()

    listings, meals_saved, meals_recovered = _load_live_context()

    if not api_key:
        return ChatResponse(
            reply=_fallback_chat_reply(
                listings,
                meals_saved,
                "Groq API key is not configured yet in .env.",
            ),
            model=model,
            source="fallback",
        )

    hold_seconds = get_hold_seconds()
    listings_text = (
        "\n".join(
            f"- {i['food']}: {i['remaining']}/{i['total']} portions left | diet={i['diet']} | "
            f"location={i['location']} | allergens={i['allergens']} | expires={i['expires_at_ist']} | donor={i['donor']}"
            for i in listings
        )
        or "None right now."
    )

    system_prompt = (
        "You are the SecondServe community surplus food assistant. Keep answers brief, plain, and accurate. "
        "SecondServe connects local donors (restaurants, bakeries, caterers, event halls, offices, and households) "
        "with nearby claimers (NGOs, shelters, students, workers, and neighbours). "
        "Do not use emojis or markdown headings. Never invent food listings.\n"
        f"How SecondServe works: Claimers reserve portions to get a one-time pickup code held for "
        f"{hold_seconds} seconds or until food expiry (whichever is sooner). Uncollected holds automatically return "
        "to the feed. Allergen filters hide listings with unknown allergens for safety.\n"
        f"Live stats: meals_saved={meals_saved}, meals_recovered_from_no_shows={meals_recovered}.\n"
        f"Current live listings:\n{listings_text}"
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for h in history[-6:]:
        messages.append({"role": h.role, "content": h.content})
    messages.append({"role": "user", "content": message.strip()})

    try:
        resp = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 400,
            },
            timeout=httpx.Timeout(CHAT_TIMEOUT_SECONDS),
        )
        resp.raise_for_status()
        payload = resp.json()
        reply = payload["choices"][0]["message"]["content"].strip()
        if not reply:
            raise ValueError("Empty response from Groq")
        return ChatResponse(reply=reply, model=model, source="groq")
    except Exception as exc:
        return ChatResponse(
            reply=_fallback_chat_reply(
                listings,
                meals_saved,
                "Chat model is temporarily unavailable.",
            ),
            model=model,
            source="fallback",
            api_error=format_api_error(exc),
        )
