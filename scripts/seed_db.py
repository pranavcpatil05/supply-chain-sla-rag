import os
import sqlite3
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.core.config import DB_PATH

def seed_database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("PRAGMA foreign_keys = ON;")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY,
        vendor_id INTEGER NOT NULL,
        order_value REAL NOT NULL,
        promised_date TEXT NOT NULL,
        actual_date TEXT NOT NULL,
        delay_days INTEGER NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (vendor_id) REFERENCES vendors (vendor_id)
        );
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vendors (
            vendor_id INTEGER PRIMARY KEY,
            vendor_name TEXT UNIQUE NOT NULL,
            sla_tier TEXT NOT NULL,
            historical_breaches INTEGER NOT NULL,
            active_contract INTEGER NOT NULL
        );
    """)

    vendors = [
        (1, "Bharat Express Logistics", "Tier 1", 3, 1),
        (2, "Deccan Freight Carriers", "Tier 1", 1, 1),
        (3, "Sahyadri Packaging Pvt. Ltd.", "Tier 2", 0, 1),
    ]

    cursor.executemany(
        """INSERT OR IGNORE INTO vendors
        (vendor_id, vendor_name, sla_tier, historical_breaches, active_contract)
        VALUES (?, ?, ?, ?, ?);""", vendors,
    )

    orders = [
        (4092, 1, 450000.0, "2026-12-01", "2026-12-05", 4, "Delivered Late"),
        (4093, 1, 120000.0, "2026-12-02", "2026-12-03", 1, "Delivered Late"),
        (4094, 1, 310000.0, "2026-12-04", "2026-12-13", 9, "Delivered Late"),
        (4095, 1, 200000.0, "2026-12-06", "2026-12-06", 0, "On Time"),
        (4105, 2, 300000.0, "2026-12-03", "2026-12-09", 6, "Delivered Late"),
        (4106, 2, 180000.0, "2026-12-05", "2026-12-06", 1, "Delivered Late"),
        (4107, 2, 250000.0, "2026-12-07", "2026-12-10", 3, "Delivered Late"),
        (4108, 2, 150000.0, "2026-12-08", "2026-12-08", 0, "On Time"),
        (4101, 3, 220000.0, "2026-12-01", "2026-12-03", 2, "Delivered Late"),
        (4102, 3, 400000.0, "2026-12-04", "2026-12-09", 5, "Delivered Late"),
        (4103, 3, 175000.0, "2026-12-06", "2026-12-18", 12, "Delivered Late"),
        (4104, 3, 95000.0, "2026-12-09", "2026-12-09", 0, "On Time"),
    ]

    cursor.executemany(
        """INSERT OR IGNORE INTO orders
        (order_id, vendor_id, order_value, promised_date, actual_date, delay_days, status)
        VALUES (?, ?, ?, ?, ?, ?, ?);""",
        orders,
    )

    conn.commit()
    conn.close()
    print(f"Database seeded successfully as: {DB_PATH}")

if __name__ == "__main__":
    seed_database()
