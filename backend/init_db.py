import csv
import random
import sys
from pathlib import Path

# Add the project root to sys.path so we can import backend.database
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from backend.database import get_db_connection

def create_tables():
    """Create tables and alter schema if needed."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Create suppliers table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS suppliers (
                supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT NOT NULL,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                website TEXT,
                email TEXT,
                phone TEXT,
                years_in_business INTEGER,
                rating REAL
            )
        """)

        # 2. Create products table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                product_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                product_name TEXT NOT NULL,
                material TEXT,
                size TEXT,
                customization TEXT,
                minimum_order_quantity INTEGER,
                base_unit_price REAL,
                lead_time_days INTEGER,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
            )
        """)

        # 3. Create certifications table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS certifications (
                certification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER NOT NULL,
                gst_verified BOOLEAN,
                iso_certified BOOLEAN,
                export_license BOOLEAN,
                FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id)
            )
        """)
        
        # 4. Alter certifications table to add trust_score if it doesn't exist
        cursor.execute("PRAGMA table_info(certifications)")
        columns = [info[1] for info in cursor.fetchall()]
        if 'trust_score' not in columns:
            cursor.execute("ALTER TABLE certifications ADD COLUMN trust_score INTEGER")

        conn.commit()

def calculate_trust_score(gst_verified, iso_certified, export_license, years, rating):
    score = 0
    if gst_verified:
        score += 20
    if iso_certified:
        score += 20
    if export_license:
        score += 10
        
    if years >= 20:
        score += 20
    elif years >= 11:
        score += 15
    elif years >= 6:
        score += 10
    else:
        score += 5
        
    if rating >= 4.8:
        score += 30
    elif rating >= 4.5:
        score += 25
    elif rating >= 4.2:
        score += 20
    elif rating >= 3.8:
        score += 15
    else:
        score += 10
        
    return min(100, max(0, score))

def seed_from_csv(cursor) -> int:
    """Load the committed catalogue spreadsheets into the database.

    These CSVs are the same corpus the shipped supplier profiles and the MCP
    tools describe, so seeding from them makes a fresh checkout - and a fresh
    deployment - deterministic instead of randomly generated. Ids are explicit
    and inserts use INSERT OR REPLACE, so running it again is idempotent.

    Returns the number of suppliers in the database afterwards.
    """
    data_dir = project_root / "data"

    def rows(pattern):
        path = next(iter(sorted(data_dir.glob(pattern))), None)
        if path is None:
            return []
        with path.open(newline="", encoding="utf-8-sig") as handle:
            return list(csv.DictReader(handle))

    for row in rows("supplier_id,company_name*.csv"):
        cursor.execute(
            """
            INSERT OR REPLACE INTO suppliers
            (supplier_id, company_name, city, state, website, email, phone,
             years_in_business, rating)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["supplier_id"]), row["company_name"], row["city"],
                row["state"], row["website"], row["email"], row["phone"],
                int(row["years_in_business"]), float(row["rating"]),
            ),
        )

    for row in rows("product_id,supplier_id*.csv"):
        cursor.execute(
            """
            INSERT OR REPLACE INTO products
            (product_id, supplier_id, category, product_name, material, size,
             customization, minimum_order_quantity, base_unit_price,
             lead_time_days)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["product_id"]), int(row["supplier_id"]), row["category"],
                row["product_name"], row["material"], row["size"],
                row["customization"], int(row["minimum_order_quantity"]),
                float(row["base_unit_price"]), int(row["lead_time_days"]),
            ),
        )

    for row in rows("certification_id,supplier_id*.csv"):
        cursor.execute(
            """
            INSERT OR REPLACE INTO certifications
            (certification_id, supplier_id, gst_verified, iso_certified,
             export_license, trust_score)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(row["certification_id"]), int(row["supplier_id"]),
                int(row["gst_verified"]), int(row["iso_certified"]),
                int(row["export_license"]), int(row["trust_score"]),
            ),
        )

    cursor.execute("SELECT COUNT(*) FROM suppliers")
    return cursor.fetchone()[0]


def populate_sample_data():
    """Populate tables with realistic sample data if we don't have enough."""
    target_suppliers = 60
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # First, ensure any existing certifications have their trust_score calculated
        cursor.execute("""
            SELECT c.certification_id, c.gst_verified, c.iso_certified, c.export_license,
                   s.years_in_business, s.rating
            FROM certifications c
            JOIN suppliers s ON c.supplier_id = s.supplier_id
            WHERE c.trust_score IS NULL
        """)
        records_to_update = cursor.fetchall()
        for rec in records_to_update:
            t_score = calculate_trust_score(rec[1], rec[2], rec[3], rec[4], rec[5])
            cursor.execute("UPDATE certifications SET trust_score = ? WHERE certification_id = ?", (t_score, rec[0]))
        if records_to_update:
            conn.commit()

        # Check current supplier count
        cursor.execute("SELECT COUNT(*) FROM suppliers")
        current_count = cursor.fetchone()[0]
        
        if current_count >= target_suppliers:
            print(f"Database already contains {current_count} suppliers. Skipping generation.")
            return

        # Prefer the committed spreadsheets over random generation: they are the
        # data the shipped supplier profiles describe, so a clean checkout gets
        # the same catalogue every time. Generation fills any shortfall only.
        seeded_total = seed_from_csv(cursor)
        if seeded_total:
            conn.commit()
            print(f"Seeded the catalogue from committed spreadsheets ({seeded_total} suppliers).")
            if seeded_total >= target_suppliers:
                return

        cursor.execute("SELECT COUNT(*) FROM suppliers")
        current_count = cursor.fetchone()[0]
        num_to_insert = target_suppliers - current_count
        print(f"Populating sample data... Need {num_to_insert} more suppliers.")

        cities_by_state = {
            "Maharashtra": ["Mumbai", "Pune", "Nagpur", "Nashik"],
            "Gujarat": ["Ahmedabad", "Surat", "Vadodara"],
            "Karnataka": ["Bengaluru", "Mysuru", "Hubli"],
            "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai"],
            "Delhi": ["Delhi"],
            "Uttar Pradesh": ["Noida"],
            "Haryana": ["Gurgaon"],
            "Telangana": ["Hyderabad"],
            "Rajasthan": ["Jaipur"],
            "Madhya Pradesh": ["Indore"],
            "Kerala": ["Kochi"]
        }

        company_prefixes = [
            "EcoFab", "MerchMint", "BrandHive", "PackNova", "UrbanCarry", "GiftCraft",
            "SteelSphere", "GreenWrap", "Apex", "Global Gifting", "Shreeji", "Namma Eco",
            "Mysuru Heritage", "Capital Promo", "Maharastra Printing", "Gujarat Green",
            "NCR Customized", "Madurai Textiles", "Premium", "Budget", "Swift", "Bulk",
            "CorpMerch", "Elite", "ProActive", "Prime", "Luxe", "Pristine", "Evergreen",
            "Reliable", "Supreme", "Dynamic", "Pinnacle", "Aura", "Zenith", "Vibrant",
            "Ascend", "Noble", "Core", "First Choice", "Stellar", "NextGen"
        ]
        company_suffixes = [
            "Industries", "Solutions", "Manufacturing", "Works", "India", "Products",
            "Packaging", "Merchandising", "Gifts", "Traders", "Crafts", "Items",
            "Bag House", "Corp", "Enterprises", "Makers", "Goods", "Studios", "Ventures"
        ]
        
        personalities = [
            "Premium Manufacturer", "Budget Manufacturer", "Eco-friendly Manufacturer", 
            "Fast Delivery Specialist", "Bulk Order Specialist", "Corporate Merchandise Specialist", 
            "Bottle Specialist", "Bag Specialist", "Packaging Specialist", "Multi-category Manufacturer"
        ]

        products_data = {
            "BOTTLES": [
                {"name": "Stainless Steel Bottle (750 ml)", "materials": ["Stainless Steel 304"], "price_range": (180, 350)},
                {"name": "Stainless Steel Bottle (1 L)", "materials": ["Stainless Steel 304"], "price_range": (200, 350)},
                {"name": "Copper Bottle (1 L)", "materials": ["Copper"], "price_range": (450, 900)},
                {"name": "Bamboo Bottle (750 ml)", "materials": ["Bamboo + Steel"], "price_range": (300, 700)}
            ],
            "BAGS": [
                {"name": "Cotton Tote Bag", "materials": ["Cotton Canvas"], "price_range": (90, 250)},
                {"name": "Laptop Backpack", "materials": ["Polyester", "Nylon"], "price_range": (500, 1500)},
                {"name": "Duffel Bag", "materials": ["Polyester", "Cotton Canvas"], "price_range": (400, 1200)},
                {"name": "Drawstring Bag", "materials": ["Nylon", "Cotton Canvas"], "price_range": (100, 300)}
            ],
            "PACKAGING": [
                {"name": "Paper Gift Bag", "materials": ["Kraft Paper"], "price_range": (10, 50)},
                {"name": "Gift Box", "materials": ["Corrugated Board"], "price_range": (20, 120)},
                {"name": "Corrugated Shipping Box", "materials": ["Corrugated Board"], "price_range": (15, 100)},
                {"name": "Eco Packaging Box", "materials": ["Kraft Paper", "Corrugated Board"], "price_range": (20, 100)}
            ]
        }

        cursor.execute("SELECT company_name FROM suppliers")
        existing_names = set([row[0] for row in cursor.fetchall()])
        
        inserted = 0

        while inserted < num_to_insert:
            name = f"{random.choice(company_prefixes)} {random.choice(company_suffixes)}"
            if name in existing_names:
                continue
            existing_names.add(name)

            state = random.choice(list(cities_by_state.keys()))
            city = random.choice(cities_by_state[state])

            website_name = name.lower().replace(' ', '').replace('&', '')
            website = f"https://www.{website_name}.in"
            email = f"sales@{website_name}.in"
            phone = f"+91 98{random.randint(10000000, 99999999)}"
            years_in_business = random.randint(2, 30)
            
            personality = random.choice(personalities)
            
            rating_chance = random.random()
            if rating_chance < 0.10: # Few high
                rating = round(random.uniform(4.8, 4.9), 1)
            elif rating_chance > 0.95: # Very few below 3.8
                rating = round(random.uniform(3.0, 3.7), 1)
            else: # Most suppliers
                rating = round(random.uniform(4.0, 4.7), 1)
                
            if personality == "Premium Manufacturer" and rating < 4.5:
                rating = round(random.uniform(4.5, 4.9), 1)

            cursor.execute("""
                INSERT INTO suppliers 
                (company_name, city, state, website, email, phone, years_in_business, rating)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (name, city, state, website, email, phone, years_in_business, rating))
            
            supplier_id = cursor.lastrowid

            gst_verified = random.random() < 0.95
            iso_certified = random.random() < 0.70
            export_license = random.random() < 0.40

            trust_score = calculate_trust_score(gst_verified, iso_certified, export_license, years_in_business, rating)

            cursor.execute("""
                INSERT INTO certifications 
                (supplier_id, gst_verified, iso_certified, export_license, trust_score)
                VALUES (?, ?, ?, ?, ?)
            """, (supplier_id, gst_verified, iso_certified, export_license, trust_score))

            supplier_categories = []
            if personality == "Bottle Specialist":
                supplier_categories = ["BOTTLES"]
            elif personality == "Bag Specialist":
                supplier_categories = ["BAGS"]
            elif personality == "Packaging Specialist":
                supplier_categories = ["PACKAGING"]
            elif personality in ["Premium Manufacturer", "Budget Manufacturer", "Fast Delivery Specialist", "Bulk Order Specialist", "Multi-category Manufacturer", "Corporate Merchandise Specialist"]:
                all_cats = list(products_data.keys())
                num_cats = random.randint(1, 3)
                supplier_categories = random.sample(all_cats, num_cats)
            elif personality == "Eco-friendly Manufacturer":
                supplier_categories = random.sample(["BOTTLES", "BAGS", "PACKAGING"], random.randint(1, 2))

            if not supplier_categories:
                supplier_categories = ["BOTTLES", "BAGS"]

            num_products = random.randint(2, 4)
            for _ in range(num_products):
                category = random.choice(supplier_categories)
                
                available_products = products_data[category]
                if personality == "Eco-friendly Manufacturer":
                    eco_products = [p for p in available_products if any(eco in p['name'] for eco in ['Bamboo', 'Cotton', 'Paper', 'Eco', 'Copper'])]
                    if eco_products:
                        available_products = eco_products
                
                product_info = random.choice(available_products)
                product_name = product_info["name"]
                material = random.choice(product_info["materials"])
                
                size = "Standard"
                if category == "BOTTLES":
                    size = "750 ml" if "750" in product_name else "1 L"
                elif category == "BAGS":
                    size = random.choice(["Medium", "Large"])

                if category == "BOTTLES":
                    cust = random.choice(["Laser Engraving", "Screen Printing", "UV Printing"])
                elif category == "BAGS":
                    cust = random.choice(["Screen Printing", "Embroidery", "Heat Transfer Printing"])
                else: 
                    cust = random.choice(["Screen Printing", "UV Printing"])

                if personality == "Premium Manufacturer":
                    moq = random.choice([100, 200, 500])
                elif personality in ["Budget Manufacturer", "Bulk Order Specialist"]:
                    moq = random.choice([1000, 2000, 5000])
                else:
                    moq = random.choice([200, 500, 1000])

                if personality == "Fast Delivery Specialist":
                    lead_time = random.randint(7, 12)
                elif personality == "Bulk Order Specialist":
                    lead_time = random.randint(20, 35)
                else:
                    lead_time = random.randint(14, 21)
                    
                min_p, max_p = product_info["price_range"]
                if personality == "Premium Manufacturer":
                    price = round(random.uniform(min_p + (max_p-min_p)*0.5, max_p), 2)
                elif personality == "Budget Manufacturer":
                    price = round(random.uniform(min_p, min_p + (max_p-min_p)*0.4), 2)
                else:
                    price = round(random.uniform(min_p, max_p), 2)

                cursor.execute("""
                    INSERT INTO products 
                    (supplier_id, category, product_name, material, size, customization, 
                     minimum_order_quantity, base_unit_price, lead_time_days)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    supplier_id, category, product_name, material, size, cust, 
                    moq, price, lead_time
                ))
            
            inserted += 1

        conn.commit()
        print(f"Sample data populated. Added {inserted} new suppliers.")

def main():
    print("Initializing database...")
    create_tables()
    populate_sample_data()
    print("Database initialization complete.")

if __name__ == "__main__":
    main()
