import sqlite3
from app.core.config import DB_PATH

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_order_with_vendor(order_id: int) -> dict | None:
    """Fetch exact order details joined with its vendor metadata."""
    query = """
        SELECT 
            o.order_id,
            o.order_value,
            o.promised_date,
            o.actual_date,
            o.delay_days,
            o.status,
            v.vendor_id,
            v.vendor_name,
            v.sla_tier,
            v.historical_breaches,
            v.active_contract
        FROM orders o
        INNER JOIN vendors v ON o.vendor_id = v.vendor_id
        WHERE o.order_id = ?;
    """
    with get_connection() as conn:
        row = conn.execute(query, (order_id,)).fetchone()
        return dict(row) if row else None

def list_vendor_names() -> list[str]:
    """Return all official vendor names for LLM entity matching."""
    query = "SELECT vendor_name FROM vendors ORDER BY vendor_name;"
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
    return [row['vendor_name'] for row in rows]