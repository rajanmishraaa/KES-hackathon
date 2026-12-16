from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
import secrets
import sqlite3

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.chat import answer_chat
from app.db import (
    decode_allergens,
    decode_included_items,
    encode_allergens,
    encode_included_items,
    expire_holds,
    get_connection,
    get_hold_seconds,
    init_db,
    is_vercel,
    parse_utc_str,
    to_ist_str,
    to_utc_str,
    transaction,
    utc_now,
)
from app.parser import estimate_nutrition, parse_donor_message
from app.uploads import MAX_UPLOAD_BYTES, get_uploads_dir, is_valid_photo_path, process_and_save_photo
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ClaimCancel,
    ClaimCreate,
    ClaimOut,
    ClaimVerify,
    DonorDashboardOut,
    DonorListingSummary,
    DonorProfileOut,
    FeedbackCreate,
    FeedbackOut,
    ListingCreate,
    ListingOut,
    ListingParseOut,
    ListingParseRequest,
    NutritionEstimateOut,
    NutritionEstimateRequest,
    RecentDonorComment,
    StatsOut,
    TopDonor,
    UserOut,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if is_vercel():
        conn = get_connection()
        try:
            user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        finally:
            conn.close()
        if user_count == 0:
            from seed import seed_database

            seed_database()
    yield


app = FastAPI(title="SecondServe API", version="1.0.0", lifespan=lifespan)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


_LISTING_SELECT = """
    SELECT
        l.*,
        u.name AS donor_name,
        COALESCE(fr.rating_count, 0) AS donor_rating_count,
        fr.avg_rating AS donor_average_rating
    FROM listings l
    JOIN users u ON u.id = l.donor_id
    LEFT JOIN (
        SELECT donor_id, COUNT(*) AS rating_count, AVG(rating) AS avg_rating
        FROM feedback
        GROUP BY donor_id
    ) fr ON fr.donor_id = l.donor_id
"""


def _row_to_listing_out(row, now_str: str | None = None) -> ListingOut:
    decoded = decode_allergens(row["allergens"])
    keys = row.keys()
    rating_count = int(row["donor_rating_count"]) if "donor_rating_count" in keys and row["donor_rating_count"] is not None else 0
    raw_avg = row["donor_average_rating"] if "donor_average_rating" in keys else None
    avg_rating = round(float(raw_avg), 1) if rating_count > 0 and raw_avg is not None else None
    included = decode_included_items(row["included_items"]) if "included_items" in keys else []
    compare_now = now_str or to_utc_str(utc_now())
    return ListingOut(
        id=row["id"],
        donor_id=row["donor_id"],
        donor_name=row["donor_name"] if "donor_name" in keys else "",
        donor_average_rating=avg_rating,
        donor_rating_count=rating_count,
        food=row["food"],
        total=row["total"],
        remaining=row["remaining"],
        diet=row["diet"],
        location=row["location"],
        allergens=decoded,
        allergens_unknown=(decoded is None),
        expires_at=to_ist_str(row["expires_at"]),
        photo_path=row["photo_path"] if "photo_path" in keys else None,
        included_items=included,
        is_expired=(row["expires_at"] <= compare_now),
        calories=row["calories"] if "calories" in keys else None,
        protein_g=row["protein_g"] if "protein_g" in keys else None,
        carbs_g=row["carbs_g"] if "carbs_g" in keys else None,
        fat_g=row["fat_g"] if "fat_g" in keys else None,
        nutrition_source=row["nutrition_source"] if "nutrition_source" in keys else None,
    )


def _row_to_claim_out(row) -> ClaimOut:
    keys = row.keys()
    feedback_created = row["feedback_created_at"] if "feedback_created_at" in keys else None
    return ClaimOut(
        id=row["id"],
        listing_id=row["listing_id"],
        claimer_id=row["claimer_id"],
        qty=row["qty"],
        pickup_code=row["pickup_code"],
        status=row["status"],
        created_at=to_ist_str(row["created_at"]),
        hold_until=to_ist_str(row["hold_until"]),
        food=row["food"] if "food" in keys else "",
        location=row["location"] if "location" in keys else "",
        claimer_name=row["claimer_name"] if "claimer_name" in keys else "",
        donor_id=row["donor_id"] if "donor_id" in keys else None,
        donor_name=row["donor_name"] if "donor_name" in keys else "",
        feedback_rating=row["feedback_rating"] if "feedback_rating" in keys else None,
        feedback_comment=row["feedback_comment"] if "feedback_comment" in keys else None,
        feedback_created_at=to_ist_str(feedback_created) if feedback_created else None,
    )


def _generate_pickup_code() -> str:
    return secrets.token_hex(3).upper()


def _fetch_claim_row(conn, claim_id: int):
    return conn.execute(
        """
        SELECT
            c.*,
            l.food AS food,
            l.location AS location,
            l.donor_id AS donor_id,
            cu.name AS claimer_name,
            du.name AS donor_name,
            f.rating AS feedback_rating,
            f.comment AS feedback_comment,
            f.created_at AS feedback_created_at
        FROM claims c
        JOIN listings l ON l.id = c.listing_id
        JOIN users cu ON cu.id = c.claimer_id
        JOIN users du ON du.id = l.donor_id
        LEFT JOIN feedback f ON f.claim_id = c.id
        WHERE c.id = ?
        """,
        (claim_id,),
    ).fetchone()


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/config")
def get_config() -> dict[str, bool]:
    return {"demo_mode": is_vercel()}


@app.post("/uploads/photo", status_code=status.HTTP_201_CREATED)
async def upload_photo(file: UploadFile = File(...)):
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    photo_url = process_and_save_photo(raw)
    return {"photo_path": photo_url}


@app.get("/uploads/{filename}", include_in_schema=False)
def serve_uploaded_photo(filename: str):
    if not is_valid_photo_path(f"/uploads/{filename}"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    target = get_uploads_dir() / filename
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found")
    return FileResponse(target)


@app.get("/users", response_model=list[UserOut])
def get_users() -> list[UserOut]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT id, name, role FROM users ORDER BY role DESC, id ASC").fetchall()
        return [UserOut(id=r["id"], name=r["name"], role=r["role"]) for r in rows]
    finally:
        conn.close()


@app.post("/listings/parse", response_model=ListingParseOut)
def parse_listing(payload: ListingParseRequest) -> ListingParseOut:
    return parse_donor_message(payload.text)


@app.post("/listings/estimate-nutrition", response_model=NutritionEstimateOut)
def estimate_listing_nutrition(payload: NutritionEstimateRequest) -> NutritionEstimateOut:
    return estimate_nutrition(payload.food, payload.diet, payload.included_items)


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest) -> ChatResponse:
    return answer_chat(payload.message, payload.history)


@app.post("/listings", response_model=ListingOut, status_code=status.HTTP_201_CREATED)
def create_listing(payload: ListingCreate) -> ListingOut:
    now = utc_now()
    expires_utc_str = to_utc_str(payload.expires_at)
    if parse_utc_str(expires_utc_str) <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="expires_at must be in the future")

    conn = get_connection()
    try:
        donor = conn.execute("SELECT id, role FROM users WHERE id = ?", (payload.donor_id,)).fetchone()
        if not donor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")
        if donor["role"] != "donor":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is not a donor")

        if not is_valid_photo_path(payload.photo_path):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid photo_path")

        allergens_to_store = None if (payload.allergens_unknown or payload.allergens is None) else payload.allergens
        allergens_json = encode_allergens(allergens_to_store)
        included_json = encode_included_items(payload.included_items)
        has_any_nutrition = any(
            v is not None for v in (payload.calories, payload.protein_g, payload.carbs_g, payload.fat_g)
        )
        nutrition_source = (payload.nutrition_source or "donor") if has_any_nutrition else None
        with transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO listings (
                    donor_id, food, total, remaining, diet, location, allergens, expires_at, photo_path, included_items,
                    calories, protein_g, carbs_g, fat_g, nutrition_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.donor_id,
                    payload.food.strip(),
                    payload.total,
                    payload.total,
                    payload.diet.strip().lower(),
                    payload.location.strip(),
                    allergens_json,
                    expires_utc_str,
                    payload.photo_path,
                    included_json,
                    payload.calories,
                    payload.protein_g,
                    payload.carbs_g,
                    payload.fat_g,
                    nutrition_source,
                ),
            )
            listing_id = cur.lastrowid

        row = conn.execute(
            f"{_LISTING_SELECT} WHERE l.id = ?",
            (listing_id,),
        ).fetchone()
        return _row_to_listing_out(row)
    finally:
        conn.close()


@app.get("/listings", response_model=list[ListingOut])
def get_listings(
    diet: str | None = Query(default=None),
    exclude_allergens: str | None = Query(
        default=None,
        description="Comma-separated allergens to exclude (e.g. nuts,dairy). Hides listings with unknown allergens.",
    ),
) -> list[ListingOut]:
    now = utc_now()
    now_str = to_utc_str(now)
    excluded = (
        {a.strip().lower() for a in exclude_allergens.split(",") if a.strip()}
        if exclude_allergens
        else set()
    )
    if "nuts" in excluded or "nut" in excluded:
        excluded.update(
            {
                "nuts",
                "nut",
                "cashew",
                "cashews",
                "almond",
                "almonds",
                "walnut",
                "walnuts",
                "pistachio",
                "pistachios",
                "pista",
                "peanut",
                "peanuts",
                "hazelnut",
                "hazelnuts",
                "pecan",
                "pecans",
            }
        )

    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        query = f"""
            {_LISTING_SELECT}
            WHERE l.remaining > 0 AND l.expires_at > ?
        """
        params: list[object] = [now_str]
        if diet:
            cleaned_diet = diet.strip().lower()
            if cleaned_diet == "veg":
                # Vegan dishes qualify as veg in the Veg toggle filter
                query += " AND LOWER(l.diet) IN ('veg', 'vegan')"
            else:
                query += " AND LOWER(l.diet) = LOWER(?)"
                params.append(cleaned_diet)
        query += " ORDER BY l.expires_at ASC"

        rows = conn.execute(query, params).fetchall()
        results: list[ListingOut] = []
        for row in rows:
            decoded = decode_allergens(row["allergens"])
            if excluded:
                # Hide listings whose allergens are unknown or match any excluded allergen
                if decoded is None:
                    continue
                if set(decoded) & excluded:
                    continue
            results.append(_row_to_listing_out(row, now_str))
        return results
    finally:
        conn.close()


@app.get("/listings/{listing_id}", response_model=ListingOut)
def get_listing_detail(listing_id: int) -> ListingOut:
    now = utc_now()
    now_str = to_utc_str(now)
    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        row = conn.execute(f"{_LISTING_SELECT} WHERE l.id = ?", (listing_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found")
        return _row_to_listing_out(row, now_str)
    finally:
        conn.close()


@app.get("/claims", response_model=list[ClaimOut])
def get_claims(
    claimer_id: int | None = Query(default=None),
    donor_id: int | None = Query(default=None),
) -> list[ClaimOut]:
    now = utc_now()
    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        query = """
            SELECT
                c.*,
                l.food AS food,
                l.location AS location,
                l.donor_id AS donor_id,
                cu.name AS claimer_name,
                du.name AS donor_name,
                f.rating AS feedback_rating,
                f.comment AS feedback_comment,
                f.created_at AS feedback_created_at
            FROM claims c
            JOIN listings l ON l.id = c.listing_id
            JOIN users cu ON cu.id = c.claimer_id
            JOIN users du ON du.id = l.donor_id
            LEFT JOIN feedback f ON f.claim_id = c.id
            WHERE 1=1
        """
        params: list[object] = []
        if claimer_id is not None:
            query += " AND c.claimer_id = ?"
            params.append(claimer_id)
        if donor_id is not None:
            query += " AND l.donor_id = ?"
            params.append(donor_id)
        query += " ORDER BY c.id DESC"

        rows = conn.execute(query, params).fetchall()
        return [_row_to_claim_out(r) for r in rows]
    finally:
        conn.close()


@app.post("/claims", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def create_claim(payload: ClaimCreate) -> ClaimOut:
    if payload.qty < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="qty must be at least 1")

    now = utc_now()
    now_str = to_utc_str(now)

    conn = get_connection()
    try:
        claimer = conn.execute("SELECT id, role FROM users WHERE id = ?", (payload.claimer_id,)).fetchone()
        if not claimer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claimer not found")
        if claimer["role"] != "claimer":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is not a claimer")

        listing_exists = conn.execute("SELECT id FROM listings WHERE id = ?", (payload.listing_id,)).fetchone()
        if not listing_exists:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Listing not found")

        with transaction(conn):
            expire_holds(conn, now)

            update_res = conn.execute(
                """
                UPDATE listings
                SET remaining = remaining - ?
                WHERE id = ? AND remaining >= ? AND expires_at > ?
                """,
                (payload.qty, payload.listing_id, payload.qty, now_str),
            )
            if update_res.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Not enough remaining portions or listing has expired",
                )

            listing_row = conn.execute(
                "SELECT expires_at FROM listings WHERE id = ?",
                (payload.listing_id,),
            ).fetchone()
            listing_expiry = parse_utc_str(listing_row["expires_at"])
            hold_limit = now + timedelta(seconds=get_hold_seconds())
            hold_until_dt = min(hold_limit, listing_expiry)
            hold_until_str = to_utc_str(hold_until_dt)

            pickup_code = _generate_pickup_code()
            while conn.execute("SELECT 1 FROM claims WHERE pickup_code = ?", (pickup_code,)).fetchone():
                pickup_code = _generate_pickup_code()

            cur = conn.execute(
                """
                INSERT INTO claims (listing_id, claimer_id, qty, pickup_code, status, created_at, hold_until)
                VALUES (?, ?, ?, ?, 'reserved', ?, ?)
                """,
                (payload.listing_id, payload.claimer_id, payload.qty, pickup_code, now_str, hold_until_str),
            )
            claim_id = cur.lastrowid

        row = _fetch_claim_row(conn, claim_id)
        return _row_to_claim_out(row)
    finally:
        conn.close()


@app.post("/claims/verify", response_model=ClaimOut)
def verify_claim(payload: ClaimVerify) -> ClaimOut:
    now = utc_now()
    code = payload.pickup_code.strip().upper()

    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

            row = conn.execute(
                """
                SELECT c.*, l.donor_id
                FROM claims c
                JOIN listings l ON c.listing_id = l.id
                WHERE c.pickup_code = ?
                """,
                (code,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pickup code not found")
            if row["donor_id"] != payload.donor_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Pickup code does not belong to this donor's listing",
                )
            if row["status"] != "reserved":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Claim cannot be verified because status is '{row['status']}'",
                )

            res = conn.execute(
                "UPDATE claims SET status = 'collected' WHERE id = ? AND status = 'reserved'",
                (row["id"],),
            )
            if res.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is no longer reserved",
                )

        updated = _fetch_claim_row(conn, row["id"])
        return _row_to_claim_out(updated)
    finally:
        conn.close()


@app.post("/claims/{claim_id}/cancel", response_model=ClaimOut)
def cancel_claim(claim_id: int, payload: ClaimCancel) -> ClaimOut:
    now = utc_now()
    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

            row = conn.execute(
                "SELECT id, listing_id, claimer_id, qty, status FROM claims WHERE id = ?",
                (claim_id,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found")
            if row["claimer_id"] != payload.claimer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the claimer who made this reservation can cancel it",
                )
            if row["status"] != "reserved":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Reservation cannot be cancelled because status is '{row['status']}'",
                )

            res = conn.execute(
                """
                UPDATE claims
                SET status = 'cancelled'
                WHERE id = ? AND claimer_id = ? AND status = 'reserved'
                """,
                (claim_id, payload.claimer_id),
            )
            if res.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Reservation is no longer reserved",
                )

            conn.execute(
                """
                UPDATE listings
                SET remaining = MIN(total, remaining + ?)
                WHERE id = ?
                """,
                (row["qty"], row["listing_id"]),
            )

        updated = _fetch_claim_row(conn, claim_id)
        return _row_to_claim_out(updated)
    finally:
        conn.close()


@app.post("/claims/{claim_id}/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_claim_feedback(claim_id: int, payload: FeedbackCreate) -> FeedbackOut:
    now = utc_now()
    now_str = to_utc_str(now)
    cleaned_comment = payload.comment.strip() if payload.comment else ""
    stored_comment = cleaned_comment or None

    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

            claim_row = conn.execute(
                """
                SELECT c.id, c.listing_id, c.claimer_id, c.status, l.donor_id
                FROM claims c
                JOIN listings l ON l.id = c.listing_id
                WHERE c.id = ?
                """,
                (claim_id,),
            ).fetchone()
            if not claim_row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found")
            if claim_row["claimer_id"] != payload.claimer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the claimer who collected this reservation can rate it",
                )
            if claim_row["status"] != "collected":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Feedback is only allowed after collection (current status: '{claim_row['status']}')",
                )

            existing = conn.execute("SELECT id FROM feedback WHERE claim_id = ?", (claim_id,)).fetchone()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Feedback has already been submitted for this reservation",
                )

            try:
                cur = conn.execute(
                    """
                    INSERT INTO feedback (claim_id, listing_id, donor_id, claimer_id, rating, comment, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        claim_id,
                        claim_row["listing_id"],
                        claim_row["donor_id"],
                        payload.claimer_id,
                        payload.rating,
                        stored_comment,
                        now_str,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Feedback has already been submitted for this reservation",
                ) from exc

            fb_id = cur.lastrowid

        row = conn.execute("SELECT * FROM feedback WHERE id = ?", (fb_id,)).fetchone()
        return FeedbackOut(
            id=row["id"],
            claim_id=row["claim_id"],
            listing_id=row["listing_id"],
            donor_id=row["donor_id"],
            rating=row["rating"],
            comment=row["comment"],
            created_at=to_ist_str(row["created_at"]),
        )
    finally:
        conn.close()


@app.get("/stats", response_model=StatsOut)
def get_stats() -> StatsOut:
    now = utc_now()
    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        meals_saved = conn.execute(
            "SELECT COALESCE(SUM(qty), 0) AS total FROM claims WHERE status = 'collected'"
        ).fetchone()["total"]

        meals_recovered = conn.execute(
            "SELECT COALESCE(SUM(qty), 0) AS total FROM claims WHERE status = 'expired'"
        ).fetchone()["total"]

        donor_rows = conn.execute(
            """
            SELECT
                u.id AS donor_id,
                u.name AS name,
                COALESCE(SUM(CASE WHEN c.status = 'collected' THEN c.qty ELSE 0 END), 0) AS meals_saved
            FROM users u
            LEFT JOIN listings l ON l.donor_id = u.id
            LEFT JOIN claims c ON c.listing_id = l.id
            WHERE u.role = 'donor'
            GROUP BY u.id, u.name
            ORDER BY meals_saved DESC, u.id ASC
            """
        ).fetchall()

        top_donors = [
            TopDonor(donor_id=r["donor_id"], name=r["name"], meals_saved=r["meals_saved"])
            for r in donor_rows
        ]
        return StatsOut(
            meals_saved=meals_saved,
            meals_recovered_from_no_shows=meals_recovered,
            top_donors=top_donors,
        )
    finally:
        conn.close()


def _build_donor_profile(conn, donor_id: int, donor_name: str) -> DonorProfileOut:
    """Aggregate public donor stats and recent comments without exposing claimer or code details."""
    listing_agg = conn.execute(
        """
        SELECT
            COUNT(*) AS listings_posted,
            COALESCE(SUM(total), 0) AS meals_listed
        FROM listings
        WHERE donor_id = ?
        """,
        (donor_id,),
    ).fetchone()

    meals_given = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN c.status = 'collected' THEN c.qty ELSE 0 END), 0) AS meals_given
        FROM claims c
        JOIN listings l ON l.id = c.listing_id
        WHERE l.donor_id = ?
        """,
        (donor_id,),
    ).fetchone()["meals_given"]

    rating_agg = conn.execute(
        """
        SELECT
            COUNT(*) AS rating_count,
            AVG(rating) AS avg_rating
        FROM feedback
        WHERE donor_id = ?
        """,
        (donor_id,),
    ).fetchone()

    rating_count = rating_agg["rating_count"]
    avg_rating = round(float(rating_agg["avg_rating"]), 1) if rating_count > 0 and rating_agg["avg_rating"] is not None else None

    comment_rows = conn.execute(
        """
        SELECT f.id, l.food, f.rating, f.comment, f.created_at
        FROM feedback f
        JOIN listings l ON l.id = f.listing_id
        WHERE f.donor_id = ? AND f.comment IS NOT NULL AND TRIM(f.comment) != ''
        ORDER BY f.id DESC
        LIMIT 10
        """,
        (donor_id,),
    ).fetchall()

    return DonorProfileOut(
        donor_id=donor_id,
        donor_name=donor_name,
        listings_posted=listing_agg["listings_posted"],
        meals_listed=listing_agg["meals_listed"],
        meals_given=meals_given,
        average_rating=avg_rating,
        rating_count=rating_count,
        recent_comments=[
            RecentDonorComment(
                id=r["id"],
                food=r["food"],
                rating=r["rating"],
                comment=r["comment"],
                created_at=to_ist_str(r["created_at"]),
            )
            for r in comment_rows
        ],
    )


@app.get("/donors/{donor_id}/profile", response_model=DonorProfileOut)
def get_donor_profile(donor_id: int) -> DonorProfileOut:
    now = utc_now()
    conn = get_connection()
    try:
        donor = conn.execute("SELECT id, name, role FROM users WHERE id = ?", (donor_id,)).fetchone()
        if not donor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")
        if donor["role"] != "donor":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is not a donor")

        with transaction(conn):
            expire_holds(conn, now)

        return _build_donor_profile(conn, donor["id"], donor["name"])
    finally:
        conn.close()


@app.get("/donors/{donor_id}/dashboard", response_model=DonorDashboardOut)
def get_donor_dashboard(donor_id: int) -> DonorDashboardOut:
    now = utc_now()
    now_str = to_utc_str(now)
    conn = get_connection()
    try:
        donor = conn.execute("SELECT id, name, role FROM users WHERE id = ?", (donor_id,)).fetchone()
        if not donor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Donor not found")
        if donor["role"] != "donor":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User is not a donor")

        with transaction(conn):
            expire_holds(conn, now)

        rows = conn.execute(
            """
            SELECT *
            FROM listings
            WHERE donor_id = ?
            ORDER BY
                CASE WHEN remaining > 0 AND expires_at > ? THEN 0 ELSE 1 END ASC,
                expires_at ASC
            """,
            (donor_id, now_str),
        ).fetchall()

        listings_out: list[DonorListingSummary] = []
        open_count = 0
        for row in rows:
            is_expired = row["expires_at"] <= now_str
            if is_expired:
                item_status = "expired"
            elif row["remaining"] <= 0:
                item_status = "sold_out"
            else:
                item_status = "open"
                open_count += 1

            decoded = decode_allergens(row["allergens"])
            listings_out.append(
                DonorListingSummary(
                    id=row["id"],
                    food=row["food"],
                    total=row["total"],
                    remaining=row["remaining"],
                    diet=row["diet"],
                    location=row["location"],
                    allergens=decoded,
                    allergens_unknown=(decoded is None),
                    expires_at=to_ist_str(row["expires_at"]),
                    status=item_status,
                    photo_path=row["photo_path"] if "photo_path" in row.keys() else None,
                    included_items=decode_included_items(row["included_items"]) if "included_items" in row.keys() else [],
                )
            )

        agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN c.status = 'reserved' THEN c.qty ELSE 0 END), 0) AS reserved,
                COALESCE(SUM(CASE WHEN c.status = 'collected' THEN c.qty ELSE 0 END), 0) AS collected,
                COALESCE(SUM(CASE WHEN c.status IN ('expired', 'cancelled') THEN c.qty ELSE 0 END), 0) AS returned
            FROM claims c
            JOIN listings l ON l.id = c.listing_id
            WHERE l.donor_id = ?
            """,
            (donor_id,),
        ).fetchone()

        return DonorDashboardOut(
            donor_id=donor["id"],
            donor_name=donor["name"],
            open_listings=open_count,
            portions_reserved=agg["reserved"],
            meals_collected=agg["collected"],
            portions_returned=agg["returned"],
            listings=listings_out,
            profile=_build_donor_profile(conn, donor["id"], donor["name"]),
        )
    finally:
        conn.close()
