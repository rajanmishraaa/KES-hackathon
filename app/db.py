import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=False)

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
DEFAULT_DB_PATH = ROOT_DIR / "secondserve.db"


def is_vercel() -> bool:
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


def get_db_path() -> str:
    custom = os.environ.get("SECONDSERVE_DB_PATH", "").strip()
    if custom:
        return custom
    if is_vercel():
        return "/tmp/secondserve.db"
    return str(DEFAULT_DB_PATH)


def get_hold_seconds() -> int:
    raw = os.environ.get("HOLD_SECONDS", "900")
    try:
        val = int(raw)
        return max(1, val)
    except ValueError:
        return 900


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_utc_str(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_utc_str(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def to_ist_str(utc_str: str) -> str:
    dt = parse_utc_str(utc_str)
    return dt.astimezone(IST).isoformat(timespec="seconds")


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 30000;")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        conn.execute("ROLLBACK;")
        raise


def init_db(db_path: str | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('donor', 'claimer'))
            );

            CREATE TABLE IF NOT EXISTS listings (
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
                included_items TEXT DEFAULT NULL,
                calories INTEGER DEFAULT NULL,
                protein_g REAL DEFAULT NULL,
                carbs_g REAL DEFAULT NULL,
                fat_g REAL DEFAULT NULL,
                nutrition_source TEXT DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                claim_id INTEGER NOT NULL UNIQUE REFERENCES claims(id),
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                donor_id INTEGER NOT NULL REFERENCES users(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                comment TEXT DEFAULT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        _migrate_claims_status_check(conn)
        _migrate_listings_photo_path(conn)
        _migrate_listings_included_items(conn)
        _migrate_listings_nutrition(conn)
    finally:
        conn.close()


def _migrate_listings_photo_path(conn: sqlite3.Connection) -> None:
    """Safely add photo_path column to existing listings tables without losing data."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(listings)").fetchall()}
    if "photo_path" not in cols:
        conn.execute("ALTER TABLE listings ADD COLUMN photo_path TEXT DEFAULT NULL;")


def _migrate_listings_included_items(conn: sqlite3.Connection) -> None:
    """Safely add included_items column to existing listings tables without losing data."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(listings)").fetchall()}
    if "included_items" not in cols:
        conn.execute("ALTER TABLE listings ADD COLUMN included_items TEXT DEFAULT NULL;")


def _migrate_listings_nutrition(conn: sqlite3.Connection) -> None:
    """Safely add optional macronutrient columns to existing listings tables without losing data."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(listings)").fetchall()}
    alter_stmts = [
        ("calories", "ALTER TABLE listings ADD COLUMN calories INTEGER DEFAULT NULL;"),
        ("protein_g", "ALTER TABLE listings ADD COLUMN protein_g REAL DEFAULT NULL;"),
        ("carbs_g", "ALTER TABLE listings ADD COLUMN carbs_g REAL DEFAULT NULL;"),
        ("fat_g", "ALTER TABLE listings ADD COLUMN fat_g REAL DEFAULT NULL;"),
        ("nutrition_source", "ALTER TABLE listings ADD COLUMN nutrition_source TEXT DEFAULT NULL;"),
    ]
    for col_name, stmt in alter_stmts:
        if col_name not in cols:
            conn.execute(stmt)


def _migrate_claims_status_check(conn: sqlite3.Connection) -> None:
    """Safely rebuild claims table if an older DB lacks 'cancelled' in status CHECK."""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'claims'"
    ).fetchone()
    if not row or not row["sql"] or "'cancelled'" in row["sql"]:
        return

    conn.execute("PRAGMA foreign_keys = OFF;")
    try:
        conn.execute("BEGIN IMMEDIATE;")
        conn.execute(
            """
            CREATE TABLE claims_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL REFERENCES listings(id),
                claimer_id INTEGER NOT NULL REFERENCES users(id),
                qty INTEGER NOT NULL CHECK(qty > 0),
                pickup_code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK(status IN ('reserved', 'collected', 'expired', 'cancelled')),
                created_at TEXT NOT NULL,
                hold_until TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            INSERT INTO claims_new (id, listing_id, claimer_id, qty, pickup_code, status, created_at, hold_until)
            SELECT id, listing_id, claimer_id, qty, pickup_code, status, created_at, hold_until FROM claims;
            """
        )
        conn.execute("DROP TABLE claims;")
        conn.execute("ALTER TABLE claims_new RENAME TO claims;")
        conn.execute("COMMIT;")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON;")


def expire_holds(conn: sqlite3.Connection, now: datetime | None = None) -> int:
    """
    Transition all reserved claims whose hold_until <= now to 'expired'
    and restore their qty to the corresponding listing's remaining stock.
    Must be called inside an active transaction.
    Returns total portions restored.
    """
    now_str = to_utc_str(now or utc_now())
    rows = conn.execute(
        """
        SELECT id, listing_id, qty
        FROM claims
        WHERE status = 'reserved' AND hold_until <= ?
        """,
        (now_str,),
    ).fetchall()

    restored = 0
    for row in rows:
        res = conn.execute(
            """
            UPDATE claims
            SET status = 'expired'
            WHERE id = ? AND status = 'reserved'
            """,
            (row["id"],),
        )
        if res.rowcount == 1:
            conn.execute(
                """
                UPDATE listings
                SET remaining = MIN(total, remaining + ?)
                WHERE id = ?
                """,
                (row["qty"], row["listing_id"]),
            )
            restored += row["qty"]
    return restored


def decode_allergens(raw: str | None) -> list[str] | None:
    """Return None when allergens are unknown, or a normalized list of strings."""
    if raw is None:
        return None
    if raw == "":
        return []
    try:
        parsed = json.loads(raw)
        if parsed is None:
            return None
        if isinstance(parsed, list):
            return [str(a).strip().lower() for a in parsed if str(a).strip()]
    except json.JSONDecodeError:
        pass
    return [a.strip().lower() for a in raw.split(",") if a.strip()]


def encode_allergens(allergens: list[str] | None) -> str | None:
    """Return NULL when allergens are unknown, or JSON array string."""
    if allergens is None:
        return None
    cleaned = sorted({a.strip().lower() for a in allergens if a.strip()})
    return json.dumps(cleaned)


def normalize_included_items(items: list[str] | None) -> list[str]:
    """Normalize package item strings while preserving donor-specified order."""
    if not items:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in items:
        val = " ".join(str(raw).strip().split())
        if not val:
            continue
        low = val.lower()
        if low in seen:
            continue
        seen.add(low)
        cleaned.append(val)
    return cleaned


def decode_included_items(raw: str | None) -> list[str]:
    """Return list of included package items, or [] if none listed."""
    if raw is None or raw == "":
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return normalize_included_items([str(x) for x in parsed])
    except json.JSONDecodeError:
        pass
    return normalize_included_items(raw.split(","))


def encode_included_items(items: list[str] | None) -> str | None:
    """Return NULL when no items were specified, else JSON array string."""
    cleaned = normalize_included_items(items)
    if not cleaned:
        return None
    return json.dumps(cleaned)
