"""
One-time migration: JSON dataset → PostgreSQL
Run once: python3 data/migrate_to_postgres.py
"""
import json
import sys
from pathlib import Path

# Allow running from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from data.db import get_connection, create_schema, is_db_available

DATASET_PATH = Path(__file__).resolve().parent.parent / "datasets" / "customer_order_dataset.json"

def migrate():
    if not is_db_available():
        print("❌ Cannot connect to PostgreSQL. Check DB_HOST/DB_NAME settings.")
        return False

    print("🚀 Starting migration: JSON → PostgreSQL")
    create_schema()

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    conn = get_connection()
    with conn.cursor() as cur:
        customers_inserted = 0
        orders_inserted    = 0
        skipped            = 0

        for customer in data:
            cid  = customer.get("customer_id")
            name = customer.get("name", "Unknown")

            # Upsert customer
            cur.execute("""
                INSERT INTO customers (customer_id, name)
                VALUES (%s, %s)
                ON CONFLICT (customer_id) DO UPDATE SET name = EXCLUDED.name
            """, (cid, name))
            customers_inserted += 1

            for order in customer.get("orders", []):
                oid = order.get("order_id")
                if not oid:
                    skipped += 1
                    continue

                cur.execute("""
                    INSERT INTO orders
                        (order_id, customer_id, product, platform, status, payment_mode, amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (order_id) DO UPDATE SET
                        status       = EXCLUDED.status,
                        payment_mode = EXCLUDED.payment_mode,
                        amount       = EXCLUDED.amount
                """, (
                    oid,
                    cid,
                    order.get("product", ""),
                    order.get("platform", ""),
                    order.get("status", ""),
                    order.get("payment_mode", ""),
                    float(order.get("amount", 0)),
                ))
                orders_inserted += 1

    print(f"✅ Migration complete!")
    print(f"   👤 Customers : {customers_inserted}")
    print(f"   📦 Orders    : {orders_inserted}")
    print(f"   ⚠️  Skipped   : {skipped}")
    return True

if __name__ == "__main__":
    migrate()
