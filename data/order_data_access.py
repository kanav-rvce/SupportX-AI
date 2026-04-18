"""
Data access layer — PostgreSQL primary, JSON fallback.
Same public API as before so nothing else in the codebase breaks.
"""
import json
import re
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from data.db import get_connection, is_db_available

# ── JSON fallback ─────────────────────────────────────────────────────────────
_DATASET_PATH = Path(__file__).resolve().parent.parent / "datasets" / "customer_order_dataset.json"
_JSON_CACHE: Optional[List[Dict]] = None

def _load_json() -> List[Dict]:
    global _JSON_CACHE
    if _JSON_CACHE is None:
        with open(_DATASET_PATH, "r", encoding="utf-8") as f:
            _JSON_CACHE = json.load(f)
        print(f"📂 JSON fallback loaded: {len(_JSON_CACHE)} customers")
    return _JSON_CACHE


# ── Order lookup ──────────────────────────────────────────────────────────────

def get_order_by_id(order_id) -> Optional[Dict[str, Any]]:
    """
    Look up an order by its ID (e.g. 'ORD54582' or 54582).
    Returns a dict with order + customer info, or None.
    """
    # Normalise: accept 'ORD54582', '54582', 54582
    raw = str(order_id).strip().upper()
    numeric = re.sub(r'[^0-9]', '', raw)          # '54582'
    full_id = f"ORD{numeric}" if numeric else raw  # 'ORD54582'

    # ── PostgreSQL path ───────────────────────────────────────────────────────
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT o.order_id, o.product, o.platform, o.status,
                           o.payment_mode, o.amount,
                           c.name AS customer_name, c.customer_id
                    FROM   orders   o
                    JOIN   customers c ON c.customer_id = o.customer_id
                    WHERE  o.order_id = %s
                """, (full_id,))
                row = cur.fetchone()
                if row:
                    cols = ['order_id','product','platform','status',
                            'payment_mode','amount','customer_name','customer_id']
                    result = dict(zip(cols, row))
                    result['amount'] = float(result['amount'])
                    print(f"✅ [DB] Order {full_id}: {result['product']} – {result['status']}")
                    return result
                print(f"❌ [DB] Order {full_id} not found")
                return None
        except Exception as e:
            print(f"⚠️  DB query failed, falling back to JSON: {e}")

    # ── JSON fallback ─────────────────────────────────────────────────────────
    for customer in _load_json():
        for order in customer.get("orders", []):
            oid = str(order.get("order_id", "")).upper()
            if oid == full_id or re.sub(r'[^0-9]', '', oid) == numeric:
                result = order.copy()
                result['customer_name'] = customer.get('name')
                result['customer_id']   = customer.get('customer_id')
                print(f"✅ [JSON] Order {full_id}: {result['product']} – {result['status']}")
                return result
    print(f"❌ [JSON] Order {full_id} not found")
    return None


# ── Customer lookup ───────────────────────────────────────────────────────────

def get_customer_by_id(customer_id: str) -> Optional[Dict[str, Any]]:
    """
    Look up a customer and all their orders.
    Returns a rich profile dict, or None.
    """
    cid = customer_id.strip().upper()

    # ── PostgreSQL path ───────────────────────────────────────────────────────
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                # Customer row
                cur.execute(
                    "SELECT customer_id, name FROM customers WHERE customer_id = %s",
                    (cid,)
                )
                row = cur.fetchone()
                if not row:
                    # Try partial match
                    cur.execute(
                        "SELECT customer_id, name FROM customers WHERE customer_id LIKE %s",
                        (f"%{cid}%",)
                    )
                    row = cur.fetchone()
                if not row:
                    print(f"❌ [DB] Customer {cid} not found")
                    return None

                db_cid, name = row

                # Orders
                cur.execute("""
                    SELECT order_id, product, platform, status, payment_mode, amount
                    FROM   orders
                    WHERE  customer_id = %s
                    ORDER  BY created_at DESC
                """, (db_cid,))
                orders = [
                    dict(zip(['order_id','product','platform','status','payment_mode','amount'], r))
                    for r in cur.fetchall()
                ]
                for o in orders:
                    o['amount'] = float(o['amount'])

                profile = _build_profile(db_cid, name, orders)
                print(f"✅ [DB] Customer {db_cid}: {name}, {len(orders)} orders")
                return profile
        except Exception as e:
            print(f"⚠️  DB query failed, falling back to JSON: {e}")

    # ── JSON fallback ─────────────────────────────────────────────────────────
    for customer in _load_json():
        stored = customer.get('customer_id', '').upper()
        if stored == cid or cid in stored or stored in cid:
            orders = customer.get('orders', [])
            profile = _build_profile(
                customer.get('customer_id'), customer.get('name', 'Unknown'), orders
            )
            print(f"✅ [JSON] Customer {cid}: {profile['customer_name']}, {len(orders)} orders")
            return profile
    print(f"❌ [JSON] Customer {cid} not found")
    return None


def _build_profile(cid: str, name: str, orders: List[Dict]) -> Dict[str, Any]:
    """Build a standardised customer profile dict."""
    summary = {'total_amount': 0, 'delivered': 0, 'in_transit': 0, 'returned': 0, 'pending': 0}
    for o in orders:
        summary['total_amount'] += float(o.get('amount', 0))
        s = o.get('status', '').lower()
        if 'delivered' in s:       summary['delivered']  += 1
        elif 'transit' in s:       summary['in_transit'] += 1
        elif 'returned' in s:      summary['returned']   += 1
        else:                      summary['pending']    += 1
    return {
        'customer_id':    cid,
        'customer_name':  name,
        'total_orders':   len(orders),
        'orders':         orders,
        'order_summary':  summary,
    }


# ── All customers (for stats / admin) ────────────────────────────────────────

def get_all_customers() -> List[Dict]:
    if is_db_available():
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT customer_id, name FROM customers ORDER BY customer_id")
                return [{'customer_id': r[0], 'name': r[1]} for r in cur.fetchall()]
        except Exception as e:
            print(f"⚠️  DB query failed: {e}")
    return [{'customer_id': c['customer_id'], 'name': c['name']} for c in _load_json()]
