import json
import os
import re
from datetime import datetime, timedelta
from typing import Any

import httpx

from app.db import IST
from app.schemas import ListingParseOut

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
AI_TIMEOUT_SECONDS = 8.0

_ALLERGEN_HINTS: dict[str, tuple[str, ...]] = {
    "dairy": ("paneer", "cheese", "butter", "milk", "curd", "yogurt", "ghee", "lassi", "cream", "raita", "kheer"),
    "gluten": ("naan", "roti", "chapati", "paratha", "bread", "sandwich", "pasta", "noodle", "samosa", "puri", "bhatura", "cake", "bun"),
    "peanuts": ("peanut", "groundnut"),
    "nuts": ("cashew", "almond", "walnut", "pistachio", "pista", "nut"),
    "soy": ("soy", "soya", "tofu"),
    "eggs": ("egg", "omelette", "omelet"),
    "sesame": ("sesame", "til"),
}


def _normalize_diet(value: str | None) -> str | None:
    if not value:
        return None
    low = value.strip().lower()
    if "non" in low and "veg" in low:
        return "non-veg"
    if "vegan" in low:
        return "vegan"
    if "veg" in low:
        return "veg"
    return None


def _normalize_expires_at(value: str | None, now_ist: datetime) -> str | None:
    if not value or not isinstance(value, str):
        return None
    cleaned = value.strip()
    try:
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        else:
            dt = dt.astimezone(IST)
        if dt <= now_ist:
            return None
        return dt.isoformat(timespec="minutes")
    except ValueError:
        return None


def _extract_time_ist(text: str, now_ist: datetime) -> tuple[str | None, tuple[int, int] | None]:
    pattern = re.compile(
        r"(?:(?:good\s+)?(?:till|until|before|by|upto|up\s+to)\s*)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b"
        r"|(?:(?:good\s+)?(?:till|until|before|by|upto|up\s+to)\s+)(\d{1,2}):(\d{2})\b",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None, None

    if match.group(1):
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        ampm = match.group(3).lower()
        if hour < 1 or hour > 12 or minute > 59:
            return None, None
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
    else:
        hour = int(match.group(4))
        minute = int(match.group(5))
        if hour > 23 or minute > 59:
            return None, None

    candidate = now_ist.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now_ist:
        candidate += timedelta(days=1)
    return candidate.isoformat(timespec="minutes"), match.span()


def regex_parse_message(text: str, now_ist: datetime | None = None) -> ListingParseOut:
    now_ist = now_ist or datetime.now(IST)
    cleaned = " ".join(text.strip().split())

    expires_at, time_span = _extract_time_ist(cleaned, now_ist)

    wo_time = cleaned
    if time_span:
        wo_time = (cleaned[: time_span[0]] + " " + cleaned[time_span[1] :]).strip(" ,.-")

    diet: str | None = None
    diet_match = re.search(r"\b(non[- ]?veg(?:etarian)?|vegan|veg(?:etarian)?)\b", wo_time, re.IGNORECASE)
    if diet_match:
        diet = _normalize_diet(diet_match.group(1))

    total: int | None = None
    qty_match = re.search(r"\b([1-9]\d{0,3})\b", wo_time)
    if qty_match:
        total = int(qty_match.group(1))

    location: str | None = None
    loc_match = re.search(
        r"\b(?:at|in|near|from)\s+([A-Za-z0-9][A-Za-z0-9\s\-&]{1,40}?)(?=\s*(?:,|;|\b(?:good|till|until|before|by)\b|$))",
        wo_time,
        re.IGNORECASE,
    )
    if loc_match:
        location = loc_match.group(1).strip(" ,.-")

    food_str = wo_time
    if loc_match:
        food_str = (food_str[: loc_match.start()] + " " + food_str[loc_match.end() :]).strip()
    if qty_match:
        food_str = re.sub(rf"\b{qty_match.group(1)}\b", "", food_str, count=1)
    if diet_match:
        food_str = re.sub(re.escape(diet_match.group(0)), "", food_str, count=1, flags=re.IGNORECASE)
    food_str = re.sub(r"\b(?:portions?|plates?|servings?|meals?|of|good|left|available)\b", "", food_str, flags=re.IGNORECASE)
    food_str = " ".join(food_str.strip(" ,.-?!").split())
    food: str | None = food_str if (len(food_str) >= 2 and any(ch.isalpha() for ch in food_str)) else None

    low_text = cleaned.lower()
    inferred = sorted(
        {allergen for allergen, keywords in _ALLERGEN_HINTS.items() if any(kw in low_text for kw in keywords)}
    )
    if inferred:
        allergens: list[str] | None = inferred
        allergens_unknown = False
    else:
        allergens = None
        allergens_unknown = True

    if not any([food, total, location, diet, expires_at]):
        return ListingParseOut(
            source="empty_fallback",
            allergens=None,
            allergens_unknown=True,
            warning="Could not extract details automatically. Fill in the form manually.",
        )

    return ListingParseOut(
        food=food,
        total=total,
        diet=diet,
        location=location,
        expires_at=expires_at,
        allergens=allergens,
        allergens_unknown=allergens_unknown,
        source="regex_fallback",
        warning="AI parser unavailable; prefilled using basic text rules. Please review before posting.",
    )


def _extraction_prompt(text: str, now_ist: datetime) -> str:
    return (
        f"Current local time (IST, +05:30): {now_ist.isoformat(timespec='minutes')}.\n"
        "Extract surplus food listing details from the donor message below.\n"
        "Return a JSON object with exactly these keys:\n"
        '- "food": string or null (concise food item name)\n'
        '- "total": integer >= 1 or null (number of portions)\n'
        '- "diet": one of "veg", "non-veg", "vegan", or null\n'
        '- "location": string or null (pickup spot)\n'
        '- "expires_at": ISO-8601 datetime string in +05:30 (e.g. "2026-12-16T16:00+05:30") or null\n'
        '- "allergens": array of lowercase strings (e.g. ["dairy", "gluten", "nuts", "peanuts", "soy", "eggs", "sesame"]), '
        "[] if definitely allergen-free, or null if uncertain.\n\n"
        f"Donor message: {text}"
    )


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _validate_extracted_dict(data: dict[str, Any], now_ist: datetime, source: str) -> ListingParseOut:
    if not isinstance(data, dict):
        raise ValueError("Model did not return a JSON object")

    food = data.get("food")
    if food is not None:
        food = str(food).strip() or None

    raw_total = data.get("total")
    total: int | None = None
    if raw_total is not None and not isinstance(raw_total, bool):
        val = int(raw_total)
        if val >= 1:
            total = val

    diet = _normalize_diet(data.get("diet"))
    location = data.get("location")
    if location is not None:
        location = str(location).strip() or None

    expires_at = _normalize_expires_at(data.get("expires_at"), now_ist)

    raw_allergens = data.get("allergens")
    if raw_allergens is None:
        allergens: list[str] | None = None
        allergens_unknown = True
    elif isinstance(raw_allergens, list):
        allergens = sorted({str(a).strip().lower() for a in raw_allergens if str(a).strip()})
        allergens_unknown = False
    else:
        raise ValueError("Invalid allergens field")

    if not any([food, total, diet, location, expires_at]):
        raise ValueError("Model returned empty fields")

    return ListingParseOut(
        food=food,
        total=total,
        diet=diet,
        location=location,
        expires_at=expires_at,
        allergens=allergens,
        allergens_unknown=allergens_unknown,
        source=source,
        warning=None,
    )


def _call_gemini(text: str, api_key: str, model: str, now_ist: datetime) -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": _extraction_prompt(text, now_ist)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1,
        },
    }
    resp = httpx.post(
        url,
        params={"key": api_key},
        json=body,
        timeout=httpx.Timeout(AI_TIMEOUT_SECONDS),
    )
    resp.raise_for_status()
    payload = resp.json()
    candidates = payload.get("candidates") or []
    raw_text = candidates[0]["content"]["parts"][0]["text"]
    return json.loads(_strip_json_fences(raw_text))


def _call_groq(text: str, api_key: str, model: str, now_ist: datetime) -> dict[str, Any]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You extract structured surplus food listing details and respond strictly with valid JSON.",
            },
            {
                "role": "user",
                "content": _extraction_prompt(text, now_ist),
            },
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
    }
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        json=body,
        timeout=httpx.Timeout(AI_TIMEOUT_SECONDS),
    )
    resp.raise_for_status()
    payload = resp.json()
    raw_text = payload["choices"][0]["message"]["content"]
    return json.loads(_strip_json_fences(raw_text))


def parse_donor_message(text: str) -> ListingParseOut:
    now_ist = datetime.now(IST)
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_model = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL

    if gemini_key:
        try:
            data = _call_gemini(text, api_key=gemini_key, model=gemini_model, now_ist=now_ist)
            return _validate_extracted_dict(data, now_ist=now_ist, source="gemini")
        except Exception:
            pass

    if groq_key:
        try:
            data = _call_groq(text, api_key=groq_key, model=groq_model, now_ist=now_ist)
            return _validate_extracted_dict(data, now_ist=now_ist, source="groq")
        except Exception:
            pass

    return regex_parse_message(text, now_ist=now_ist)
