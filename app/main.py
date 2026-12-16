from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
import secrets

from fastapi import FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.chat import answer_chat
from app.db import (
    decode_allergens,
    encode_allergens,
    expire_holds,
    get_connection,
    get_hold_seconds,
    init_db,
    parse_utc_str,
    to_ist_str,
    to_utc_str,
    transaction,
    utc_now,
)
from app.parser import parse_donor_message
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
    ListingCreate,
    ListingOut,
    ListingParseOut,
    ListingParseRequest,
    StatsOut,
    TopDonor,
    UserOut,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="SecondServe API", version="1.0.0", lifespan=lifespan)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _row_to_listing_out(row) -> ListingOut:
    decoded = decode_allergens(row["allergens"])
    keys = row.keys()
    return ListingOut(
        id=row["id"],
        donor_id=row["donor_id"],
        donor_name=row["donor_name"] if "donor_name" in keys else "",
        food=row["food"],
        total=row["total"],
        remaining=row["remaining"],
        diet=row["diet"],
        location=row["location"],
        allergens=decoded,
        allergens_unknown=(decoded is None),
        expires_at=to_ist_str(row["expires_at"]),
        photo_path=row["photo_path"] if "photo_path" in keys else None,
    )


def _row_to_claim_out(row) -> ClaimOut:
    keys = row.keys()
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
        donor_name=row["donor_name"] if "donor_name" in keys else "",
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
            cu.name AS claimer_name,
            du.name AS donor_name
        FROM claims c
        JOIN listings l ON l.id = c.listing_id
        JOIN users cu ON cu.id = c.claimer_id
        JOIN users du ON du.id = l.donor_id
        WHERE c.id = ?
        """,
        (claim_id,),
    ).fetchone()


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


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
        with transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO listings (donor_id, food, total, remaining, diet, location, allergens, expires_at, photo_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                ),
            )
            listing_id = cur.lastrowid

        row = conn.execute(
            """
            SELECT l.*, u.name AS donor_name
            FROM listings l
            JOIN users u ON u.id = l.donor_id
            WHERE l.id = ?
            """,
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

        query = """
            SELECT l.*, u.name AS donor_name
            FROM listings l
            JOIN users u ON u.id = l.donor_id
            WHERE l.remaining > 0 AND l.expires_at > ?
        """
        params: list[object] = [now_str]
        if diet:
            query += " AND LOWER(l.diet) = LOWER(?)"
            params.append(diet.strip())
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
            results.append(_row_to_listing_out(row))
        return results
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
                cu.name AS claimer_name,
                du.name AS donor_name
            FROM claims c
            JOIN listings l ON l.id = c.listing_id
            JOIN users cu ON cu.id = c.claimer_id
            JOIN users du ON du.id = l.donor_id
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
        )
    finally:
        conn.close()
