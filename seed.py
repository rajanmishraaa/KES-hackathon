from datetime import timedelta
from app.db import encode_allergens, get_connection, init_db, to_utc_str, transaction, utc_now


def seed_database(db_path: str | None = None) -> None:
    init_db(db_path)
    now = utc_now()
    conn = get_connection(db_path)
    try:
        with transaction(conn):
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
            if existing > 0:
                print("Database already seeded; skipping.")
                return

            donors = [
                ("Green Leaf Bistro", "donor"),
                ("Campus Central Cafeteria", "donor"),
            ]
            claimers = [
                ("Aarav Sharma", "claimer"),
                ("Community Hope Kitchen", "claimer"),
            ]

            donor_ids: list[int] = []
            for name, role in donors:
                cur = conn.execute("INSERT INTO users (name, role) VALUES (?, ?)", (name, role))
                donor_ids.append(cur.lastrowid)

            for name, role in claimers:
                conn.execute("INSERT INTO users (name, role) VALUES (?, ?)", (name, role))

            listings = [
                (
                    donor_ids[0],
                    "Vegetable Biryani Trays",
                    12,
                    "veg",
                    "Indiranagar, Bengaluru",
                    ["cashews"],
                    now + timedelta(hours=2),
                ),
                (
                    donor_ids[0],
                    "Paneer Butter Masala & Naan",
                    8,
                    "veg",
                    "Indiranagar, Bengaluru",
                    ["dairy", "gluten"],
                    now + timedelta(hours=3),
                ),
                (
                    donor_ids[1],
                    "Grilled Chicken Rice Bowls",
                    15,
                    "non-veg",
                    "Koramangala Campus Block B",
                    ["soy"],
                    now + timedelta(hours=1, minutes=30),
                ),
                (
                    donor_ids[1],
                    "Mixed Fruit & Oat Cups",
                    10,
                    "vegan",
                    "Koramangala Campus Block B",
                    [],
                    now + timedelta(hours=4),
                ),
                (
                    donor_ids[0],
                    "Peanut Sesame Noodle Boxes",
                    6,
                    "vegan",
                    "MG Road Kitchen",
                    ["peanuts", "sesame", "gluten"],
                    now + timedelta(hours=2, minutes=30),
                ),
            ]

            for donor_id, food, total, diet, location, allergens, exp in listings:
                conn.execute(
                    """
                    INSERT INTO listings (donor_id, food, total, remaining, diet, location, allergens, expires_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        donor_id,
                        food,
                        total,
                        total,
                        diet,
                        location,
                        encode_allergens(allergens),
                        to_utc_str(exp),
                    ),
                )
        print("Seeded 2 donors, 2 claimers, and 5 listings.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
