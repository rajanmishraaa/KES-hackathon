from contextlib import asynccontextmanager
import secrets
from datetime import timedelta
from fastapi import FastAPI, HTTPException, Query, status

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
from app.schemas import ClaimCreate, ClaimOut, ClaimVerify, ListingCreate, ListingOut, StatsOut, TopDonor


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="SecondServe API", version="1.0.0", lifespan=lifespan)


def _row_to_listing_out(row) -> ListingOut:
    return ListingOut(
        id=row["id"],
        donor_id=row["donor_id"],
        food=row["food"],
        total=row["total"],
        remaining=row["remaining"],
        diet=row["diet"],
        location=row["location"],
        allergens=decode_allergens(row["allergens"]),
        expires_at=to_ist_str(row["expires_at"]),
    )


def _row_to_claim_out(row) -> ClaimOut:
    return ClaimOut(
        id=row["id"],
        listing_id=row["listing_id"],
        claimer_id=row["claimer_id"],
        qty=row["qty"],
        pickup_code=row["pickup_code"],
        status=row["status"],
        created_at=to_ist_str(row["created_at"]),
        hold_until=to_ist_str(row["hold_until"]),
    )


def _generate_pickup_code() -> str:
    return secrets.token_hex(3).upper()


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

        allergens_json = encode_allergens(payload.allergens)
        with transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO listings (donor_id, food, total, remaining, diet, location, allergens, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.donor_id,
                    payload.food.strip(),
                    payload.total,
                    payload.total,
                    payload.diet.strip(),
                    payload.location.strip(),
                    allergens_json,
                    expires_utc_str,
                ),
            )
            listing_id = cur.lastrowid

        row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        return _row_to_listing_out(row)
    finally:
        conn.close()


@app.get("/listings", response_model=list[ListingOut])
def get_listings(
    diet: str | None = Query(default=None),
    exclude_allergens: str | None = Query(
        default=None,
        description="Comma-separated allergens to exclude (e.g. nuts,dairy)",
    ),
) -> list[ListingOut]:
    now = utc_now()
    now_str = to_utc_str(now)
    excluded = (
        {a.strip().lower() for a in exclude_allergens.split(",") if a.strip()}
        if exclude_allergens
        else set()
    )

    conn = get_connection()
    try:
        with transaction(conn):
            expire_holds(conn, now)

        query = "SELECT * FROM listings WHERE remaining > 0 AND expires_at > ?"
        params: list[object] = [now_str]
        if diet:
            query += " AND LOWER(diet) = LOWER(?)"
            params.append(diet.strip())
        query += " ORDER BY expires_at ASC"

        rows = conn.execute(query, params).fetchall()
        results: list[ListingOut] = []
        for row in rows:
            listing_allergens = set(decode_allergens(row["allergens"]))
            if excluded and (listing_allergens & excluded):
                continue
            results.append(_row_to_listing_out(row))
        return results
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

        row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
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

        updated = conn.execute("SELECT * FROM claims WHERE id = ?", (row["id"],)).fetchone()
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
