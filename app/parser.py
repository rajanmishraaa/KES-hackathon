import json
import os
import re
from datetime import datetime, timedelta
from typing import Any

import httpx

from app.db import IST
from app.schemas import ListingParseOut, NutritionEstimateOut

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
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


def format_api_error(exc: Exception) -> str:
    """Return a concise, key-safe error string for diagnostics."""
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        try:
            body = exc.response.json()
            err_msg = body.get("error", {}).get("message") or exc.response.text
        except Exception:
            err_msg = exc.response.text
        return f"HTTP {status}: {str(err_msg)[:240]}"
    msg = re.sub(r"([?&]key=)[^&\s]+", r"\1REDACTED", str(exc))
    return f"{type(exc).__name__}: {msg[:240]}"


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


def _extract_time_ist(text: str, now_ist: datetime) -> tuple[str | None, tuple[int, int] | None, bool]:
    pattern = re.compile(
        r"(?:(?:good\s+)?(?:till|until|before|by|upto|up\s+to)\s*)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b"
        r"|(?:(?:good\s+)?(?:till|until|before|by|upto|up\s+to)\s+)(\d{1,2}):(\d{2})\b",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None, None, False

    if match.group(1):
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        ampm = match.group(3).lower()
        if hour < 1 or hour > 12 or minute > 59:
            return None, None, False
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
    else:
        hour = int(match.group(4))
        minute = int(match.group(5))
        if hour > 23 or minute > 59:
            return None, None, False

    mentions_tomorrow = bool(re.search(r"\btomorrow\b", text, re.IGNORECASE))
    candidate = now_ist.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if mentions_tomorrow:
        candidate += timedelta(days=1)
    if candidate <= now_ist:
        # Do not guess tomorrow when the mentioned time has already passed today
        return None, match.span(), True
    return candidate.isoformat(timespec="minutes"), match.span(), False


def _filter_written_items(raw_items: Any, original_text: str, food_name: str | None = None) -> list[str]:
    """Keep only included items explicitly mentioned in the donor's message; never invent contents."""
    if not isinstance(raw_items, list):
        return []
    text_tokens = set(re.findall(r"[a-z0-9]+", original_text.lower()))
    food_low = (food_name or "").strip().lower()
    seen: set[str] = set()
    kept: list[str] = []
    for raw in raw_items:
        item = " ".join(str(raw).strip().split())
        if not item:
            continue
        low = item.lower()
        if food_low and low == food_low:
            continue
        tokens = re.findall(r"[a-z0-9]+", low)
        meaningful = [t for t in tokens if len(t) >= 2] or tokens
        # Every meaningful token in the item must actually appear in the donor's original message
        if not meaningful or not all(t in text_tokens for t in meaningful):
            continue
        if low in seen:
            continue
        seen.add(low)
        kept.append(item)
    return kept


def _extract_regex_included_items(text: str) -> tuple[list[str], str]:
    """Extract explicitly written included items from regex phrases or parentheses."""
    working = text
    raw_segment = ""

    paren_match = re.search(r"\(([^()]{3,200})\)", working)
    if paren_match:
        candidate = paren_match.group(1)
        if "," in candidate or re.search(r"\b(?:and|&)\b", candidate, re.IGNORECASE):
            raw_segment = candidate
            working = (working[: paren_match.start()] + " " + working[paren_match.end() :]).strip()

    if not raw_segment:
        phrase_match = re.search(
            r"\b(?:includes?|including|with|contains?)\s+([^.;]+?)(?=\s*(?:\b(?:at|in|near|from|good|till|until|before|by|left|available)\b|$))",
            working,
            re.IGNORECASE,
        )
        if phrase_match:
            candidate = phrase_match.group(1)
            if "," in candidate or re.search(r"\b(?:and|&)\b", candidate, re.IGNORECASE):
                raw_segment = candidate
                working = (working[: phrase_match.start()] + " " + working[phrase_match.end() :]).strip()

    if not raw_segment:
        return [], text

    parts = [p.strip(" .:-") for p in re.split(r",|\s+&\s+|\band\b", raw_segment, flags=re.IGNORECASE)]
    items: list[str] = []
    seen: set[str] = set()
    for p in parts:
        cleaned = " ".join(p.split())
        if len(cleaned) < 2 or not any(ch.isalpha() for ch in cleaned):
            continue
        low = cleaned.lower()
        if low in seen:
            continue
        seen.add(low)
        items.append(cleaned)
    return items, working


def regex_parse_message(
    text: str,
    now_ist: datetime | None = None,
    api_error: str | None = None,
) -> ListingParseOut:
    now_ist = now_ist or datetime.now(IST)
    cleaned = " ".join(text.strip().split())

    expires_at, time_span, time_passed = _extract_time_ist(cleaned, now_ist)

    wo_time = cleaned
    if time_span:
        wo_time = (cleaned[: time_span[0]] + " " + cleaned[time_span[1] :]).strip(" ,.-")

    included_items, wo_items = _extract_regex_included_items(wo_time)

    diet: str | None = None
    diet_match = re.search(r"\b(non[- ]?veg(?:etarian)?|vegan|veg(?:etarian)?)\b", wo_items, re.IGNORECASE)
    if diet_match:
        diet = _normalize_diet(diet_match.group(1))

    total: int | None = None
    qty_match = re.search(r"\b([1-9]\d{0,3})\b", wo_items)
    if qty_match:
        total = int(qty_match.group(1))

    location: str | None = None
    loc_match = re.search(
        r"\b(?:at|in|near|from)\s+([A-Za-z0-9][A-Za-z0-9\s\-&]{1,40}?)(?=\s*(?:,|;|\b(?:good|till|until|before|by)\b|$))",
        wo_items,
        re.IGNORECASE,
    )
    if loc_match:
        location = loc_match.group(1).strip(" ,.-")

    food_str = wo_items
    if loc_match:
        food_str = (food_str[: loc_match.start()] + " " + food_str[loc_match.end() :]).strip()
    if qty_match:
        food_str = re.sub(rf"\b{qty_match.group(1)}\b", "", food_str, count=1)
    if diet_match:
        food_str = re.sub(re.escape(diet_match.group(0)), "", food_str, count=1, flags=re.IGNORECASE)
    food_str = re.sub(
        r"\b(?:portions?|plates?|servings?|meals?|of|good|left|available|tomorrow)\b",
        "",
        food_str,
        flags=re.IGNORECASE,
    )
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
            included_items=[],
            warning="Could not extract details automatically. Fill in the form manually.",
            api_error=api_error,
        )

    if time_passed:
        warning = (
            "The mentioned expiry time has already passed today. Please set a future expiry time before posting."
        )
    else:
        warning = "AI parser unavailable; prefilled using basic text rules. Please review before posting."

    return ListingParseOut(
        food=food,
        total=total,
        diet=diet,
        location=location,
        expires_at=expires_at,
        allergens=allergens,
        allergens_unknown=allergens_unknown,
        included_items=included_items,
        source="regex_fallback",
        warning=warning,
        api_error=api_error,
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
        '- "expires_at": ISO-8601 datetime string in +05:30 (e.g. "2026-12-16T16:00+05:30") or null. '
        "IMPORTANT: If the mentioned time has already passed today relative to the current IST time and the message "
        'does NOT explicitly say "tomorrow" or a future date, you MUST return null for "expires_at" instead of guessing tomorrow.\n'
        '- "allergens": array of lowercase strings (e.g. ["dairy", "gluten", "nuts", "peanuts", "soy", "eggs", "sesame"]), '
        "[] if definitely allergen-free, or null if uncertain.\n"
        '- "included_items": array of strings listing ONLY items explicitly written in the donor message as part of the package '
        '(e.g. ["3 roti", "paneer sabzi", "dal", "rice"]). NEVER invent, guess, or assume items not written in the message; return [] if none are listed.\n\n'
        f"Donor message: {text}"
    )


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _validate_extracted_dict(
    data: dict[str, Any],
    now_ist: datetime,
    source: str,
    original_text: str,
) -> ListingParseOut:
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

    raw_expires = data.get("expires_at")
    expires_at = _normalize_expires_at(raw_expires, now_ist)

    # Guard against an LLM guessing tomorrow when the donor did not mention tomorrow
    mentions_tomorrow = bool(re.search(r"\btomorrow\b", original_text, re.IGNORECASE))
    if expires_at and not mentions_tomorrow:
        parsed_dt = datetime.fromisoformat(expires_at)
        if parsed_dt.date() > now_ist.date():
            same_day_candidate = parsed_dt.replace(year=now_ist.year, month=now_ist.month, day=now_ist.day)
            if same_day_candidate <= now_ist:
                expires_at = None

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

    included_items = _filter_written_items(data.get("included_items"), original_text, food)

    warning: str | None = None
    if expires_at is None:
        warning = "Expiry time has already passed or could not be determined. Please fix the expiry time before posting."

    return ListingParseOut(
        food=food,
        total=total,
        diet=diet,
        location=location,
        expires_at=expires_at,
        allergens=allergens,
        allergens_unknown=allergens_unknown,
        included_items=included_items,
        source=source,
        warning=warning,
        api_error=None,
    )


def _call_gemini_json(prompt: str, api_key: str, model: str) -> dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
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


def _call_groq_json(system_msg: str, prompt: str, api_key: str, model: str) -> dict[str, Any]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt},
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


def _call_gemini(text: str, api_key: str, model: str, now_ist: datetime) -> dict[str, Any]:
    return _call_gemini_json(_extraction_prompt(text, now_ist), api_key=api_key, model=model)


def _call_groq(text: str, api_key: str, model: str, now_ist: datetime) -> dict[str, Any]:
    return _call_groq_json(
        "You extract structured surplus food listing details and respond strictly with valid JSON.",
        _extraction_prompt(text, now_ist),
        api_key=api_key,
        model=model,
    )


def parse_donor_message(text: str, now_ist: datetime | None = None) -> ListingParseOut:
    now_ist = now_ist or datetime.now(IST)
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_model = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL

    errors: list[str] = []

    if gemini_key:
        try:
            data = _call_gemini(text, api_key=gemini_key, model=gemini_model, now_ist=now_ist)
            return _validate_extracted_dict(data, now_ist=now_ist, source="gemini", original_text=text)
        except Exception as exc:
            errors.append(f"Gemini: {format_api_error(exc)}")

    if groq_key:
        try:
            data = _call_groq(text, api_key=groq_key, model=groq_model, now_ist=now_ist)
            return _validate_extracted_dict(data, now_ist=now_ist, source="groq", original_text=text)
        except Exception as exc:
            errors.append(f"Groq: {format_api_error(exc)}")

    api_error = "; ".join(errors) if errors else None
    return regex_parse_message(text, now_ist=now_ist, api_error=api_error)


_VAGUE_FOOD_TERMS = {
    "food",
    "meal",
    "meals",
    "dish",
    "dishes",
    "item",
    "items",
    "snack",
    "snacks",
    "leftover",
    "leftovers",
    "box",
    "boxes",
    "packet",
    "packets",
    "something unusual",
    "unusual",
    "mystery",
}


def _has_enough_nutrition_context(food: str, included_items: list[str]) -> bool:
    if any(len(item.strip()) >= 2 for item in included_items):
        return True
    cleaned = " ".join(re.findall(r"[a-z]+", food.lower()))
    if len(cleaned) < 3 or cleaned in _VAGUE_FOOD_TERMS:
        return False
    return True


def _validate_nutrition_dict(data: dict[str, Any], source: str) -> NutritionEstimateOut:
    if not isinstance(data, dict) or data.get("available") is False:
        return NutritionEstimateOut(
            available=False,
            source="unavailable",
            warning="Not enough information to estimate nutrition. You can enter values manually or leave them blank.",
        )

    def _parse_num(val: Any, min_v: float, max_v: float, as_int: bool = False):
        if val is None or isinstance(val, bool):
            return None
        num = float(val)
        if num < min_v or num > max_v:
            raise ValueError("Nutrition estimate out of realistic range")
        return int(round(num)) if as_int else round(num, 1)

    calories = _parse_num(data.get("calories"), 0, 3000, as_int=True)
    protein_g = _parse_num(data.get("protein_g"), 0, 250)
    carbs_g = _parse_num(data.get("carbs_g"), 0, 400)
    fat_g = _parse_num(data.get("fat_g"), 0, 200)

    vals = [v for v in (calories, protein_g, carbs_g, fat_g) if v is not None]
    if not vals or all(v == 0 for v in vals):
        return NutritionEstimateOut(
            available=False,
            source="unavailable",
            warning="Nutrition not available for this description. You can enter values manually or leave them blank.",
        )

    return NutritionEstimateOut(
        calories=calories,
        protein_g=protein_g,
        carbs_g=carbs_g,
        fat_g=fat_g,
        available=True,
        source=source,
        warning=None,
    )


def estimate_nutrition(
    food: str,
    diet: str | None = None,
    included_items: list[str] | None = None,
) -> NutritionEstimateOut:
    items = [str(i).strip() for i in (included_items or []) if str(i).strip()]
    if not _has_enough_nutrition_context(food, items):
        return NutritionEstimateOut(
            available=False,
            source="unavailable",
            warning="Not enough detail to estimate nutrition. Add a dish name or included items, or enter values manually.",
        )

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    groq_model = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL

    items_str = ", ".join(items) if items else "not specified"
    diet_str = (diet or "unspecified").strip()
    prompt = (
        "Estimate approximate macronutrients PER SINGLE PORTION for this Indian/community surplus food listing.\n"
        "Return a JSON object with exactly these keys:\n"
        '- "available": boolean (false if the dish is too vague/unknown to estimate reliably)\n'
        '- "calories": integer (0..3000) or null\n'
        '- "protein_g": number in grams (0..250) or null\n'
        '- "carbs_g": number in grams (0..400) or null\n'
        '- "fat_g": number in grams (0..200) or null\n'
        "If uncertain, set available=false and all numbers to null.\n"
        f"Food: {food.strip()}\n"
        f"Diet: {diet_str}\n"
        f"Included items per portion: {items_str}"
    )

    if gemini_key:
        try:
            data = _call_gemini_json(prompt, api_key=gemini_key, model=gemini_model)
            return _validate_nutrition_dict(data, source="gemini")
        except Exception:
            pass

    if groq_key:
        try:
            data = _call_groq_json(
                "You estimate approximate per-portion nutrition and respond strictly with valid JSON.",
                prompt,
                api_key=groq_key,
                model=groq_model,
            )
            return _validate_nutrition_dict(data, source="groq")
        except Exception:
            pass

    return NutritionEstimateOut(
        available=False,
        source="unavailable",
        warning="Nutrition estimate is unavailable right now. Leave blank or enter values manually.",
    )
