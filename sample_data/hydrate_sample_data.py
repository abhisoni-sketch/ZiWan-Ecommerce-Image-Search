import json
import csv
import os
import psycopg2

DATA_PATH = os.path.join(os.path.dirname(__file__), "sample_catalog.json")
DB_CONN = os.environ.get("DB_CONN", "host=localhost port=5432 dbname=postgres user=postgres password=your_secure_password")

def hydrate():
    print(f"Loading sample catalog from {DATA_PATH}...")
    with open(DATA_PATH, "r") as f:
        catalog = json.load(f)
        
    print(f"Connecting to database to insert {len(catalog)} SKUs...")
    try:
        conn = psycopg2.connect(DB_CONN)
        cur = conn.cursor()
        for item in catalog:
            cur.execute("""
                INSERT INTO product_catalog (sku, brand, price, category, gender, color, pattern, material, gcs_uri)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (sku) DO UPDATE SET
                    price = EXCLUDED.price,
                    brand = EXCLUDED.brand,
                    color = EXCLUDED.color;
            """, (
                item["sku"], item["brand"], item["price"], item["category"],
                item["gender"], item["color"], item["pattern"], item["material"], item["image_url"]
            ))
        conn.commit()
        cur.close()
        conn.close()
        print("✅ Sample catalog hydrated successfully!")
    except Exception as e:
        print("⚠️ Database connection error:", e)
        print("Skipping direct DB insert. Run with a live PostgreSQL/AlloyDB instance.")

if __name__ == "__main__":
    hydrate()
