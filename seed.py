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
            donor_rows = conn.execute("SELECT id FROM users WHERE role = 'donor' ORDER BY id ASC").fetchall()
            if not donor_rows:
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
            else:
                donor_ids = [r["id"] for r in donor_rows]
                if len(donor_ids) == 1:
                    donor_ids.append(donor_ids[0])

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
                # 15 Indian dishes (idempotent additions)
                (donor_ids[0], "Vada Pav", 18, "veg", "Dadar Station West", ["gluten"], now + timedelta(hours=2, minutes=15), ["2 vada pav", "green chutney", "fried chilli"], None),
                (donor_ids[1], "Pav Bhaji", 12, "veg", "Juhu Tara Road", ["dairy", "gluten"], now + timedelta(hours=2, minutes=30), ["bhaji", "2 butter pav", "onion", "lemon"], None),
                (donor_ids[0], "Masala Dosa", 10, "veg", "Matunga East", [], now + timedelta(hours=2, minutes=45), ["masala dosa", "sambar", "coconut chutney"], None),
                (donor_ids[1], "Idli Sambar", 16, "veg", "Chembur Gymkhana", [], now + timedelta(hours=3, minutes=15), ["4 idli", "hot sambar", "chutney"], None),
                (donor_ids[0], "Kanda Poha", 14, "veg", "Goregaon West", ["peanuts"], now + timedelta(hours=1, minutes=45), ["poha", "roasted peanuts", "sev", "lemon"], None),
                (donor_ids[1], "Rava Upma", 12, "veg", "Santacruz East", ["gluten", "cashews"], now + timedelta(hours=2, minutes=10), ["rava upma", "coconut chutney"], None),
                (donor_ids[0], "Chole Bhature", 10, "veg", "Andheri East", ["gluten", "dairy"], now + timedelta(hours=3, minutes=30), ["chole", "2 bhature", "pickle", "onion"], None),
                (donor_ids[1], "Rajma Chawal", 14, "veg", "Powai Lakefront", ["dairy"], now + timedelta(hours=3, minutes=45), ["rajma", "steamed rice", "onion"], None),
                (donor_ids[0], "Dal Rice", 15, "veg", "Kandivali East", ["dairy"], now + timedelta(hours=4, minutes=10), ["dal tadka", "steamed rice", "papad"], None),
                (donor_ids[1], "Veg Pulao", 11, "veg", "Malad East", ["cashews"], now + timedelta(hours=3, minutes=20), ["veg pulao", "boondi raita"], None),
                (donor_ids[0], "Aloo Paratha", 12, "veg", "Borivali East", ["gluten", "dairy"], now + timedelta(hours=2, minutes=50), ["2 aloo paratha", "curd", "pickle"], None),
                (donor_ids[1], "Misal Pav", 14, "veg", "Lower Parel", ["gluten"], now + timedelta(hours=2, minutes=20), ["spicy misal", "2 pav", "farsan", "onion"], None),
                (donor_ids[0], "Khaman Dhokla", 20, "veg", "Kandivali West", [], now + timedelta(hours=4, minutes=30), ["dhokla pieces", "green chutney"], None),
                (donor_ids[1], "Gulab Jamun", 24, "veg", "Bandra West", ["dairy", "gluten"], now + timedelta(hours=5), ["2 gulab jamun", "cardamom syrup"], None),
                (donor_ids[1], "Chicken Curry", 10, "non-veg", "BKC Corporate Canteen", [], now + timedelta(hours=2, minutes=35), ["chicken curry", "steamed rice"], None),
            ]

            existing_foods = {
                row["food"].strip().lower()
                for row in conn.execute("SELECT food FROM listings").fetchall()
            }

            inserted = 0
            for donor_id, food, total, diet, location, allergens, exp, included_items, nutrition in listings:
                if food.strip().lower() in existing_foods:
                    continue
                existing_foods.add(food.strip().lower())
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
                inserted += 1
        print(f"Seed complete: inserted {inserted} new listings without duplicates.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database()
