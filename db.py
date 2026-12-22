from datetime import datetime
import os
import uuid
import psycopg2
from psycopg2.extras import RealDictCursor
import streamlit as st
from supabase import Client, create_client

STORAGE_BUCKET = "garments"
_supabase: Client | None = None


def _get_secret(key: str) -> str:
    try:
        if key in st.secrets:
            val = st.secrets[key]
            if val:
                return str(val)
    except Exception:
        pass
    return os.environ.get(key, "")


def _database_url() -> str:
    url = _get_secret("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is missing. Set it in .streamlit/secrets.toml or environment variables."
        )
    return url


def get_supabase() -> Client | None:
    global _supabase
    url = _get_secret("SUPABASE_URL")
    key = _get_secret("SUPABASE_KEY")
    if not url or not key:
        return None
    if _supabase is None:
        _supabase = create_client(url, key)
    return _supabase


def get_conn():
    return psycopg2.connect(_database_url(), cursor_factory=RealDictCursor)


def upload_photo_to_supabase(
    file_bytes: bytes,
    filename: str,
    content_type: str = "image/jpeg",
) -> str:
    sb = get_supabase()
    if sb is None:
        raise RuntimeError("SUPABASE_URL or SUPABASE_KEY is missing in secrets.")
    safe_name = filename.replace("/", "_").replace("\\", "_")
    object_path = f"{int(datetime.now().timestamp())}_{uuid.uuid4().hex[:8]}_{safe_name}"
    sb.storage.from_(STORAGE_BUCKET).upload(
        path=object_path,
        file=file_bytes,
        file_options={"content-type": content_type, "upsert": "true"},
    )
    public_url = sb.storage.from_(STORAGE_BUCKET).get_public_url(object_path)
    if isinstance(public_url, dict):
        return public_url.get("publicUrl") or public_url.get("public_url") or ""
    return str(public_url)


def _convert_qmarks(sql: str) -> str:
    return sql.replace("?", "%s")


def fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(_convert_qmarks(sql), params)
            return [dict(r) for r in cur.fetchall()]


def init_db():
    # Tables are managed in Supabase SQL Editor.
    return


def seed_demo_data():
    # Branches are seeded in Supabase SQL Editor.
    return


def add_garment(
    branch_id: int,
    sku: str,
    style_code: str,
    name: str,
    age_group: str,
    color: str,
    season: str,
    image_path: str | None,
    cost_price: float,
    sell_price: float,
    stock_qty: int,
    reorder_level: int = 2,
):
    now_str = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO garments
                  (branch_id, sku, style_code, name, age_group, color, season,
                   image_path, cost_price, sell_price, stock_qty, reorder_level)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    branch_id,
                    sku,
                    style_code,
                    name,
                    age_group,
                    color,
                    season,
                    image_path,
                    cost_price,
                    sell_price,
                    stock_qty,
                    reorder_level,
                ),
            )
            gid = cur.fetchone()["id"]
            if stock_qty > 0:
                cur.execute(
                    """
                    INSERT INTO stock_ledger (branch_id, garment_id, change_qty, reason, ref_no, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (branch_id, gid, stock_qty, "Opening Stock", sku, now_str),
                )
        conn.commit()


def update_garment(
    garment_id: int,
    name: str,
    age_group: str,
    color: str,
    season: str,
    cost_price: float,
    sell_price: float,
    stock_qty: int,
    reorder_level: int,
    image_path: str | None = None,
):
    with get_conn() as conn:
        with conn.cursor() as cur:
            if image_path:
                cur.execute(
                    """
                    UPDATE garments
                    SET name=%s, age_group=%s, color=%s, season=%s,
                        cost_price=%s, sell_price=%s, stock_qty=%s, reorder_level=%s, image_path=%s
                    WHERE id=%s
                    """,
                    (
                        name,
                        age_group,
                        color,
                        season,
                        cost_price,
                        sell_price,
                        stock_qty,
                        reorder_level,
                        image_path,
                        garment_id,
                    ),
                )
            else:
                cur.execute(
                    """
                    UPDATE garments
                    SET name=%s, age_group=%s, color=%s, season=%s,
                        cost_price=%s, sell_price=%s, stock_qty=%s, reorder_level=%s
                    WHERE id=%s
                    """,
                    (
                        name,
                        age_group,
                        color,
                        season,
                        cost_price,
                        sell_price,
                        stock_qty,
                        reorder_level,
                        garment_id,
                    ),
                )
        conn.commit()


def clear_garment_photo(garment_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE garments SET image_path = NULL WHERE id = %s", (garment_id,))
        conn.commit()


def delete_garment(garment_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM garments WHERE id = %s", (garment_id,))
        conn.commit()


def receive_size_pack(
    branch_id: int,
    style_code: str,
    name: str,
    color: str,
    season: str,
    image_path: str | None,
    supplier_ref: str,
    cost_price: float,
    sell_price: float,
    pack_qty_by_age: dict[str, int],
):
    created_skus = []
    now_str = datetime.now().isoformat(timespec="seconds")
    stamp = int(datetime.now().timestamp()) % 10000
    with get_conn() as conn:
        with conn.cursor() as cur:
            for idx, (age, qty) in enumerate(pack_qty_by_age.items()):
                if qty <= 0:
                    continue
                sku = f"{style_code.upper()}-{age}-{branch_id}-{stamp}-{idx}"
                cur.execute(
                    """
                    INSERT INTO garments
                      (branch_id, sku, style_code, name, age_group, color, season,
                       image_path, cost_price, sell_price, stock_qty, reorder_level)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 2)
                    RETURNING id
                    """,
                    (
                        branch_id,
                        sku,
                        style_code,
                        name,
                        age,
                        color,
                        season,
                        image_path,
                        cost_price,
                        sell_price,
                        qty,
                    ),
                )
                gid = cur.fetchone()["id"]
                cur.execute(
                    """
                    INSERT INTO stock_ledger (branch_id, garment_id, change_qty, reason, ref_no, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (branch_id, gid, qty, "Size Pack Received", supplier_ref, now_str),
                )
                created_skus.append(sku)
        conn.commit()
    return supplier_ref, created_skus


def checkout_cart(
    branch_id: int,
    cart: list[dict],
    customer_name: str,
    customer_phone: str,
    payment_method: str,
    discount_amt: float,
    tax_pct: float,
):
    now = datetime.now()
    inv_no = f"INV-{now.strftime('%Y%m%d-%H%M%S')}"
    now_str = now.isoformat(timespec="seconds")

    subtotal = sum(item["qty"] * item["unit_price"] for item in cart)
    net = max(0.0, subtotal - discount_amt)
    tax_amt = round(net * (tax_pct / 100.0), 2)
    grand_total = round(net + tax_amt, 2)

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO invoices
                  (branch_id, invoice_no, customer_name, customer_phone, payment_method,
                   subtotal, discount_amt, tax_amt, grand_total, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    branch_id,
                    inv_no,
                    customer_name,
                    customer_phone,
                    payment_method,
                    subtotal,
                    discount_amt,
                    tax_amt,
                    grand_total,
                    now_str,
                ),
            )
            inv_id = cur.fetchone()["id"]
            for item in cart:
                gid = item["garment_id"]
                qty = item["qty"]
                unit_price = item["unit_price"]
                line_total = qty * unit_price
                cur.execute(
                    """
                    INSERT INTO invoice_items (invoice_id, garment_id, qty, unit_price, line_total)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (inv_id, gid, qty, unit_price, line_total),
                )
                cur.execute(
                    "UPDATE garments SET stock_qty = stock_qty - %s WHERE id = %s AND stock_qty >= %s",
                    (qty, gid, qty),
                )
                if cur.rowcount == 0:
                    raise ValueError(f"Insufficient stock for garment ID {gid}")
                cur.execute(
                    """
                    INSERT INTO stock_ledger (branch_id, garment_id, change_qty, reason, ref_no, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (branch_id, gid, -qty, "POS Sale", inv_no, now_str),
                )
        conn.commit()
    return inv_no, subtotal, discount_amt, tax_amt, grand_total


def get_invoice_with_items(invoice_no: str):
    invs = fetch_all(
        """
        SELECT i.*, b.code AS branch_code, b.name AS branch_name, b.city AS branch_city
        FROM invoices i
        JOIN branches b ON b.id = i.branch_id
        WHERE i.invoice_no = %s
        """,
        (invoice_no,),
    )
    if not invs:
        return None, []
    inv = invs[0]
    items = fetch_all(
        """
        SELECT ii.*, g.sku, g.name, g.age_group
        FROM invoice_items ii
        JOIN garments g ON g.id = ii.garment_id
        WHERE ii.invoice_id = %s
        """,
        (inv["id"],),
    )
    return inv, items


def record_return(
    branch_id: int,
    invoice_no: str,
    garment_id: int,
    qty: int,
    refund_amount: float,
    reason: str,
):
    now_str = datetime.now().isoformat(timespec="seconds")
    ret_ref = f"RET-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO returns_log (branch_id, invoice_no, garment_id, qty, refund_amount, reason, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (branch_id, invoice_no, garment_id, qty, refund_amount, reason, now_str),
            )
            cur.execute("UPDATE garments SET stock_qty = stock_qty + %s WHERE id = %s", (qty, garment_id))
            cur.execute(
                """
                INSERT INTO stock_ledger (branch_id, garment_id, change_qty, reason, ref_no, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (branch_id, garment_id, qty, f"Return: {reason}", ret_ref, now_str),
            )
        conn.commit()
    return ret_ref


def delete_return_entry(return_id: int, restock: bool = False):
    with get_conn() as conn:
        with conn.cursor() as cur:
            if restock:
                cur.execute("SELECT branch_id, garment_id, qty FROM returns_log WHERE id = %s", (return_id,))
                row = cur.fetchone()
                if row:
                    cur.execute(
                        "UPDATE garments SET stock_qty = GREATEST(0, stock_qty - %s) WHERE id = %s",
                        (row["qty"], row["garment_id"]),
                    )
            cur.execute("DELETE FROM returns_log WHERE id = %s", (return_id,))
        conn.commit()


def get_active_shift(branch_id: int):
    rows = fetch_all(
        "SELECT * FROM shifts WHERE branch_id = %s AND status = 'OPEN' ORDER BY id DESC LIMIT 1",
        (branch_id,),
    )
    return rows[0] if rows else None


def open_shift(branch_id: int, opening_cash: float) -> str:
    now_str = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO shifts (branch_id, status, opening_cash, opened_at)
                VALUES (%s, 'OPEN', %s, %s)
                RETURNING id
                """,
                (branch_id, opening_cash, now_str),
            )
            sid = cur.fetchone()["id"]
        conn.commit()
    return f"SHF-{sid:04d}"


def close_shift(branch_id: int, closing_cash: float):
    shift = get_active_shift(branch_id)
    if not shift:
        raise ValueError("No open shift found.")
    sales = fetch_all(
        """
        SELECT COALESCE(SUM(grand_total), 0) AS cash_sales
        FROM invoices
        WHERE branch_id = %s AND payment_method = 'Cash' AND created_at >= %s
        """,
        (branch_id, shift["opened_at"]),
    )
    expected = shift["opening_cash"] + (sales[0]["cash_sales"] if sales else 0.0)
    variance = closing_cash - expected
    now_str = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE shifts
                SET status = 'CLOSED', closing_cash = %s, expected_cash = %s, variance = %s, closed_at = %s
                WHERE id = %s
                """,
                (closing_cash, expected, variance, now_str, shift["id"]),
            )
        conn.commit()
    return expected, variance