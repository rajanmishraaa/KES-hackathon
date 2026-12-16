from datetime import timedelta
from app.db import (
    encode_allergens,
    encode_included_items,
    get_connection,
    init_db,
    to_utc_str,
    transaction,
    utc_now,
)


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
                ("Spice Garden Restaurant", "donor"),
                ("Sunrise Bakery & Caterers", "donor"),
            ]
            claimers = [
                ("Asha Shelter Network", "claimer"),
                ("Neha Verma", "claimer"),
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
                    "Grand Lotus Banquet Hall, Kandivali West",
                    ["cashews"],
                    now + timedelta(hours=2),
                    None,
                    None,
                ),
                (
                    donor_ids[0],
                    "Home-Style Veg Thali",
                    8,
                    "veg",
                    "Spice Garden Restaurant, Bandra West",
                    ["dairy", "gluten"],
                    now + timedelta(hours=3),
                    ["3 roti", "paneer sabzi", "dal", "rice", "pickle", "onion", "gulab jamun"],
                    (680, 21.0, 92.0, 22.0, "ai"),
                ),
                (
                    donor_ids[1],
                    "Grilled Chicken Rice Bowls",
                    15,
                    "non-veg",
                    "Infinity IT Park Canteen, Malad West",
                    ["soy"],
                    now + timedelta(hours=1, minutes=30),
                    ["grilled chicken", "steamed rice", "sauteed veggies"],
                    None,
                ),
                (
                    donor_ids[1],
                    "Mixed Fruit & Oat Cups",
                    10,
                    "vegan",
                    "Sunrise Bakery, Borivali West",
                    [],
                    now + timedelta(hours=4),
                    None,
                    None,
                ),
                (
                    donor_ids[0],
                    "Vegetable Sandwich Platters",
                    6,
                    "veg",
                    "Lokhandwala Community Hall, Andheri West",
                    None,
                    now + timedelta(minutes=45),
                    None,
                    None,
                ),
            ]

            for donor_id, food, total, diet, location, allergens, exp, included_items, nutrition in listings:
                calories, protein_g, carbs_g, fat_g, nut_src = nutrition or (None, None, None, None, None)
                conn.execute(
                    """
                    INSERT INTO listings (
                        donor_id, food, total, remaining, diet, location, allergens, expires_at, included_items,
                        calories, protein_g, carbs_g, fat_g, nutrition_source
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        encode_included_items(included_items),
                        calories,
                        protein_g,
                        carbs_g,
                        fat_g,
                        nut_src,
                    ),
                )
        print("Seeded 2 donors, 2 claimers, and 5 listings.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
