from html import escape
from pathlib import Path
import re
import streamlit as st
import streamlit.components.v1 as components

from db import (
    add_garment,
    checkout_cart,
    clear_garment_photo,
    close_shift,
    delete_garment,
    delete_return_entry,
    fetch_all,
    get_active_shift,
    get_invoice_with_items,
    init_db,
    open_shift,
    receive_size_pack,
    record_return,
    seed_demo_data,
    update_garment,
    upload_photo_to_supabase,
)

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
OWNER_PIN = "2026"

st.set_page_config(
    page_title="Maison Enfant - Kids Garments ERP & POS",
    page_icon="🧸",
    layout="wide",
)

init_db()
seed_demo_data()

st.markdown(
    """
<style>
.hero-banner {
    background: linear-gradient(135deg, #FF6B6B 0%, #FF9F43 50%, #FFD166 100%);
    padding: 20px 24px;
    border-radius: 18px;
    color: #FFFFFF;
    margin-bottom: 18px;
}
.hero-banner h1 { color: #FFFFFF; margin: 0; font-size: 28px; }
.hero-banner p { margin: 4px 0 0 0; font-size: 14px; opacity: 0.95; }
.kpi-card { border-radius: 16px; padding: 16px 18px; color: #FFFFFF; margin-bottom: 10px; }
.kpi-coral { background: linear-gradient(135deg, #FF6B6B, #FF8E53); }
.kpi-mint  { background: linear-gradient(135deg, #2EC4B6, #06D6A0); }
.kpi-grape { background: linear-gradient(135deg, #6C63FF, #8E85FF); }
.kpi-gold  { background: linear-gradient(135deg, #FFB703, #FB8500); }
.kpi-label { font-size: 11px; text-transform: uppercase; font-weight: 700; letter-spacing: 0.6px; }
.kpi-val   { font-size: 24px; font-weight: 800; margin-top: 4px; }
.pill-ok   { background: #E0F7F4; color: #0F766E; padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }
.pill-low  { background: #FFE4E6; color: #BE123C; padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 700; }
.pill-age  { background: #EDE9FE; color: #5B21B6; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }
.photo-box {
    background: linear-gradient(135deg, #FFF5F5, #F3F0FF);
    border: 1px dashed #D8B4FE;
    border-radius: 12px;
    padding: 28px 12px;
    text-align: center;
    color: #4C1D95;
    font-weight: 700;
    margin-bottom: 8px;
}
</style>
""",
    unsafe_allow_html=True,
)


def _save_uploaded_photo(uploaded_file, prefix: str = "item") -> str:
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", uploaded_file.name)
    content_type = uploaded_file.type or "image/jpeg"
    try:
        return upload_photo_to_supabase(
            uploaded_file.getvalue(),
            f"{prefix}_{safe_name}",
            content_type,
        )
    except Exception as exc:
        st.warning(f"Supabase Storage upload fell back to local assets/: {exc}")
        ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        target = ASSETS_DIR / f"{prefix}_{safe_name}"
        target.write_bytes(uploaded_file.getbuffer())
        return f"assets/{target.name}"


def _resolve_image(image_path: str | None) -> Path | None:
    if not image_path:
        return None
    raw = Path(image_path)
    if raw.is_absolute() and raw.exists():
        return raw
    if raw.exists():
        return raw
    candidate = ASSETS_DIR / raw.name
    return candidate if candidate.exists() else None


def _render_garment_photo(garment: dict):
    img_val = (garment.get("image_path") or "").strip()
    if img_val.startswith("http://") or img_val.startswith("https://"):
        st.image(img_val, width="stretch")
        return
    img_path = _resolve_image(img_val)
    if img_path:
        st.image(str(img_path), width="stretch")
    else:
        st.markdown(
            f"<div class='photo-box'>🧸 {escape(garment['style_code'])}<br><small>{escape(garment['color'])} - Upload photo in Catalog Manager</small></div>",
            unsafe_allow_html=True,
        )


def _render_invoice_html(inv: dict, items: list[dict]) -> str:
    rows_html = "".join(
        "<tr>"
        f"<td>{escape(it['sku'])}</td>"
        f"<td>{escape(it['name'])} ({escape(it['age_group'])})</td>"
        f"<td style='text-align:center;'>{it['qty']}</td>"
        f"<td style='text-align:right;'>PKR {it['unit_price']:,.0f}</td>"
        f"<td style='text-align:right;'>PKR {it['line_total']:,.0f}</td>"
        "</tr>"
        for it in items
    )
    return (
        "<html><head><style>"
        "body{font-family:Arial,sans-serif;margin:0;padding:14px;background:#fff;color:#1f2937;}"
        ".sheet{max-width:720px;margin:0 auto;border:2px solid #f3e8ff;border-radius:14px;padding:18px;}"
        ".head{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:flex-start;"
        "border-bottom:2px solid #ff6b6b;padding-bottom:10px;margin-bottom:14px;}"
        ".brand{font-size:20px;font-weight:800;color:#ff6b6b;}"
        "table{width:100%;border-collapse:collapse;margin:12px 0;table-layout:fixed;word-break:break-word;}"
        "th,td{padding:7px 5px;border-bottom:1px solid #e5e7eb;font-size:12px;}"
        "th{text-align:left;background:#fff7ed;}"
        ".totals{width:100%;max-width:280px;margin-left:auto;font-size:13px;}"
        ".totals div{display:flex;justify-content:space-between;padding:4px 0;}"
        ".grand{font-size:16px;font-weight:800;border-top:2px solid #111827;margin-top:6px;padding-top:8px;}"
        ".print-btn{background:#6c63ff;color:#fff;border:none;padding:7px 12px;border-radius:8px;"
        "cursor:pointer;font-weight:700;white-space:nowrap;}"
        "@media print{.print-btn{display:none;}.sheet{border:none;}}"
        "</style></head><body><div class='sheet'>"
        f"<div class='head'><div><div class='brand'>MAISON ENFANT</div>"
        f"<div style='font-size:12px;color:#4b5563;'>{escape(inv['branch_code'])} - {escape(inv['branch_name'])} ({escape(inv['branch_city'])})</div></div>"
        f"<div style='text-align:right;font-size:12px;'><div><strong>Invoice:</strong> {escape(inv['invoice_no'])}</div>"
        f"<div><strong>Date:</strong> {escape(str(inv['created_at']))}</div>"
        "<button class='print-btn' style='margin-top:8px;' onclick='window.print()'>Print / Save PDF</button></div></div>"
        f"<div style='font-size:13px;margin-bottom:10px;'><strong>Customer:</strong> {escape(inv['customer_name'])} | "
        f"<strong>Phone:</strong> {escape(inv['customer_phone'] or '-')} | "
        f"<strong>Payment:</strong> {escape(inv['payment_method'])}</div>"
        "<table><thead><tr><th>SKU</th><th>Garment</th><th style='text-align:center;'>Qty</th>"
        "<th style='text-align:right;'>Rate</th><th style='text-align:right;'>Total</th></tr></thead>"
        f"<tbody>{rows_html}</tbody></table>"
        f"<div class='totals'><div><span>Subtotal</span><span>PKR {inv['subtotal']:,.0f}</span></div>"
        f"<div><span>Discount</span><span>-PKR {inv['discount_amt']:,.0f}</span></div>"
        f"<div><span>Tax</span><span>PKR {inv['tax_amt']:,.0f}</span></div>"
        f"<div class='grand'><span>Grand Total</span><span>PKR {inv['grand_total']:,.0f}</span></div></div>"
        "</div></body></html>"
    )


def _render_print_button(invoice_html: str):
    print_js = (
        "<html><head><style>"
        "html,body{margin:0;padding:0;background:transparent;overflow:hidden;}"
        "button{width:100%;height:42px;padding:0 14px;border-radius:8px;"
        "border:1px solid #6c63ff;background:#6c63ff;color:#fff;"
        "font-family:inherit;font-size:14px;font-weight:700;cursor:pointer;"
        "white-space:nowrap;display:flex;align-items:center;justify-content:center;gap:6px;}"
        "button:hover{background:#5a52e0;}"
        "</style></head><body>"
        "<script>"
        "function openPrintReceipt(){"
        "  const html = document.getElementById('receipt_src').value;"
        "  const w = window.open('', '_blank', 'width=820,height=700');"
        "  if (w) {"
        "    w.document.open();"
        "    w.document.write(html);"
        "    w.document.close();"
        "    w.focus();"
        "    setTimeout(() => w.print(), 250);"
        "  } else {"
        "    window.parent.print();"
        "  }"
        "}"
        "</script>"
        f"<textarea id='receipt_src' style='display:none;'>{escape(invoice_html)}</textarea>"
        "<button type='button' onclick='openPrintReceipt()'>🖨️ Print Receipt</button>"
        "</body></html>"
    )
    components.html(print_js, height=46)


if "cart" not in st.session_state:
    st.session_state.cart = {}
if "last_invoice_no" not in st.session_state:
    st.session_state.last_invoice_no = ""
if "owner_unlocked" not in st.session_state:
    st.session_state.owner_unlocked = False
if "nav_page" not in st.session_state:
    st.session_state.nav_page = "Executive Overview"
if "catalog_rev" not in st.session_state:
    st.session_state.catalog_rev = 0

branches = fetch_all("SELECT id, code, name, city FROM branches ORDER BY id")
branch_labels = {f"{b['code']} - {b['name']} ({b['city']})": b["id"] for b in branches}

with st.sidebar:
    st.markdown("### 🧸 Boutique Controls")
    selected_branch_label = st.selectbox("Active Branch", list(branch_labels.keys()))
    branch_id = branch_labels[selected_branch_label]

    role = st.radio("Role View", ["Cashier / Buyer", "Owner / Manager"])
    if role == "Owner / Manager" and not st.session_state.owner_unlocked:
        pin = st.text_input("Owner PIN", type="password", placeholder="Enter 2026", key="owner_pin_input")
        if pin == OWNER_PIN:
            st.session_state.owner_unlocked = True
            st.session_state.nav_page = "Catalog Manager"
            st.rerun()
        elif pin:
            st.error("Invalid PIN")

    nav_items = [
        "Executive Overview",
        "POS Checkout",
        "Receive Size Pack",
        "Returns & Exchanges",
        "Shift / Z-Report",
        "Stock Ledger",
    ]
    if role == "Owner / Manager" and st.session_state.owner_unlocked:
        nav_items.append("Catalog Manager")
        if st.button("Lock Owner Mode", width="stretch"):
            st.session_state.owner_unlocked = False
            st.session_state.nav_page = "Executive Overview"
            st.rerun()

    if st.session_state.nav_page not in nav_items:
        st.session_state.nav_page = "Executive Overview"

    page = st.radio("Navigation", nav_items, key="nav_page")

    active_shift = get_active_shift(branch_id)
    if active_shift:
        st.success(f"Shift Open: SHF-{active_shift['id']:04d}")
    else:
        st.warning("No open register shift")

st.markdown(
    f"""
<div class="hero-banner">
    <h1>Maison Enfant - Kids Garments ERP & POS</h1>
    <p>Active Branch: <strong>{escape(selected_branch_label)}</strong></p>
</div>
""",
    unsafe_allow_html=True,
)

garments = fetch_all(
    """
    SELECT id, sku, style_code, name, age_group, color, season,
           cost_price, sell_price, stock_qty, reorder_level, image_path
    FROM garments
    WHERE branch_id = ?
    ORDER BY id DESC
    """,
    (branch_id,),
)
garments_by_id = {g["id"]: g for g in garments}

if page == "Executive Overview":
    total_units = sum(g["stock_qty"] for g in garments)
    inv_value = sum(g["stock_qty"] * g["cost_price"] for g in garments)
    rev_rows = fetch_all(
        "SELECT COALESCE(SUM(grand_total), 0) AS revenue FROM invoices WHERE branch_id = ?",
        (branch_id,),
    )
    revenue = rev_rows[0]["revenue"] if rev_rows else 0.0
    low_stock = [g for g in garments if g["stock_qty"] <= g["reorder_level"]]

    c1, c2, c3, c4 = st.columns(4)
    kpi_data = [
        (c1, "kpi-grape", "Units on Floor", f"{total_units:,}"),
        (c2, "kpi-mint", "Cost Valuation", f"PKR {inv_value:,.0f}"),
        (c3, "kpi-coral", "Invoice Revenue", f"PKR {revenue:,.0f}"),
        (c4, "kpi-gold", "Low-Stock SKUs", f"{len(low_stock)}"),
    ]
    for col, theme, label, val in kpi_data:
        col.markdown(
            f"<div class='kpi-card {theme}'><div class='kpi-label'>{label}</div><div class='kpi-val'>{val}</div></div>",
            unsafe_allow_html=True,
        )

    st.markdown("### Catalog Snapshot")
    cols = st.columns(2)
    for idx, g in enumerate(garments):
        with cols[idx % 2]:
            with st.container(border=True):
                _render_garment_photo(g)
                pill = (
                    "<span class='pill-low'>Low Stock</span>"
                    if g["stock_qty"] <= g["reorder_level"]
                    else "<span class='pill-ok'>In Stock</span>"
                )
                st.markdown(
                    f"**{escape(g['name'])}** <span class='pill-age'>{escape(g['age_group'])}</span> {pill}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"SKU: `{g['sku']}` - {g['season']} - {g['color']} - "
                    f"Stock: **{g['stock_qty']}** - Retail: **PKR {g['sell_price']:,.0f}**"
                )
                if st.button("Remove", key=f"ov_del_{branch_id}_{g['id']}", width="stretch"):
                    delete_garment(g["id"])
                    st.session_state.catalog_rev += 1
                    st.success(f"Removed {g['name']}")
                    st.rerun()

    st.markdown("### Recent Invoices & Reprint")
    invoices = fetch_all(
        """
        SELECT invoice_no, customer_name, customer_phone, payment_method, subtotal, discount_amt,
               tax_amt, grand_total, created_at
        FROM invoices
        WHERE branch_id = ?
        ORDER BY id DESC
        LIMIT 20
        """,
        (branch_id,),
    )
    st.dataframe(invoices, width="stretch")
    if invoices:
        inv_choice = st.selectbox("Select Invoice to Preview / Print", [x["invoice_no"] for x in invoices])
        inv_doc, inv_items = get_invoice_with_items(inv_choice)
        if inv_doc:
            inv_html = _render_invoice_html(inv_doc, inv_items)
            components.html(inv_html, height=460, scrolling=True)
            _render_print_button(inv_html)

elif page == "POS Checkout":
    left, right = st.columns([1.65, 1])

    with left:
        query = st.text_input("Search SKU, style, name, or age", placeholder="e.g. FRK, Velvet, 5-6Y")
        age_filter = st.radio(
            "Filter by Age Group",
            ["All", "2-3Y", "3-4Y", "4-5Y", "5-6Y", "7-8Y"],
            horizontal=True,
        )
        filtered = [
            g
            for g in garments
            if (
                not query
                or query.lower()
                in f"{g['sku']} {g['style_code']} {g['name']} {g['age_group']} {g['color']}".lower()
            )
            and (age_filter == "All" or g["age_group"] == age_filter)
        ]

        grid = st.columns(2)
        for idx, g in enumerate(filtered):
            with grid[idx % 2]:
                with st.container(border=True):
                    _render_garment_photo(g)
                    st.markdown(
                        f"**{escape(g['name'])}** <span class='pill-age'>{escape(g['age_group'])}</span>",
                        unsafe_allow_html=True,
                    )
                    st.caption(f"`{g['sku']}` - PKR {g['sell_price']:,.0f} - Stock: {g['stock_qty']}")
                    disabled = g["stock_qty"] <= 0
                    if st.button(
                        "Add to Bag" if not disabled else "Out of Stock",
                        key=f"add_{branch_id}_{g['id']}",
                        disabled=disabled,
                        width="stretch",
                    ):
                        current_qty = st.session_state.cart.get(g["id"], 0)
                        if current_qty < g["stock_qty"]:
                            st.session_state.cart[g["id"]] = current_qty + 1
                            st.rerun()
                        else:
                            st.toast("Reached available stock for this SKU.")

    with right:
        st.subheader("Shopping Bag")
        cart_items = [
            (gid, qty)
            for gid, qty in st.session_state.cart.items()
            if gid in garments_by_id and qty > 0
        ]
        if not cart_items:
            st.info("Bag is empty. Add garments from the catalog.")
        else:
            subtotal = 0.0
            for gid, qty in cart_items:
                g = garments_by_id[gid]
                line_total = g["sell_price"] * qty
                subtotal += line_total
                r1, r2, r3 = st.columns([3, 1, 1])
                r1.markdown(
                    f"**{escape(g['name'])}** ({escape(g['age_group'])})<br><small>{qty} x PKR {g['sell_price']:,.0f}</small>",
                    unsafe_allow_html=True,
                )
                if r2.button("-", key=f"dec_{gid}"):
                    if qty > 1:
                        st.session_state.cart[gid] = qty - 1
                    else:
                        st.session_state.cart.pop(gid, None)
                    st.rerun()
                if r3.button("x", key=f"rm_{gid}"):
                    st.session_state.cart.pop(gid, None)
                    st.rerun()

            customer_name = st.text_input("Customer Name", value="Walk-in Guest")
            customer_phone = st.text_input("Customer Phone", value="")
            discount_amt = st.number_input("Discount (PKR)", min_value=0.0, max_value=float(subtotal), value=0.0, step=50.0)
            tax_pct = st.number_input("Tax %", min_value=0.0, max_value=30.0, value=0.0, step=1.0)
            payment_method = st.selectbox("Payment Method", ["Cash", "Card", "Bank Transfer"])

            net = max(0.0, subtotal - discount_amt)
            tax_amt = round(net * (tax_pct / 100.0), 2)
            grand_total = round(net + tax_amt, 2)

            st.markdown(f"**Subtotal:** PKR {subtotal:,.0f}")
            st.markdown(f"**Tax:** PKR {tax_amt:,.0f}")
            st.markdown(f"### Total: PKR {grand_total:,.0f}")

            if st.button("Issue Invoice", type="primary", width="stretch"):
                try:
                    payload = [
                        {
                            "garment_id": gid,
                            "qty": qty,
                            "unit_price": garments_by_id[gid]["sell_price"],
                        }
                        for gid, qty in cart_items
                    ]
                    inv_no, sub_out, disc_out, tax_out, total_out = checkout_cart(
                        branch_id=branch_id,
                        cart=payload,
                        customer_name=customer_name,
                        customer_phone=customer_phone,
                        payment_method=payment_method,
                        discount_amt=discount_amt,
                        tax_pct=tax_pct,
                    )
                    st.session_state.last_invoice_no = inv_no
                    st.session_state.cart = {}
                    st.success(f"Invoice {inv_no} issued.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Checkout failed: {exc}")

        if st.session_state.last_invoice_no:
            inv_doc, inv_items = get_invoice_with_items(st.session_state.last_invoice_no)
            if inv_doc:
                st.markdown("### Latest Invoice")
                invoice_html = _render_invoice_html(inv_doc, inv_items)
                components.html(invoice_html, height=440, scrolling=True)

                b_print, b_dl = st.columns(2, vertical_alignment="center")
                with b_print:
                    _render_print_button(invoice_html)

                txt_lines = [
                    "MAISON ENFANT - BOUTIQUE RECEIPT",
                    f"Invoice: {inv_doc['invoice_no']}",
                    f"Customer: {inv_doc['customer_name']} ({inv_doc['customer_phone'] or '-'})",
                    f"Payment: {inv_doc['payment_method']}",
                    "-" * 36,
                ] + [
                    f"{x['sku']} ({x['age_group']}) x{x['qty']} = PKR {x['line_total']:,.0f}"
                    for x in inv_items
                ] + [
                    "-" * 36,
                    f"TOTAL: PKR {inv_doc['grand_total']:,.0f}",
                ]
                with b_dl:
                    st.download_button(
                        "Download (.txt)",
                        data="\n".join(txt_lines),
                        file_name=f"{inv_doc['invoice_no']}.txt",
                        mime="text/plain",
                        width="stretch",
                    )

elif page == "Receive Size Pack":
    st.subheader("Wholesale Size-Pack Receiving")
    rev = st.session_state.catalog_rev
    with st.form(f"size_pack_form_{branch_id}_{rev}", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        style_code = c1.text_input("Style Code", value="SLK-09")
        name = c2.text_input("Garment Name", value="")
        color = c3.text_input("Color", value="Blush Rose")

        c4, c5, c6, c7 = st.columns(4)
        season = c4.selectbox("Season", ["Winter", "Summer", "All"])
        image_path = c5.text_input("Image Path", value="assets/frock.jpg")
        cost_price = c6.number_input("Unit Cost (PKR)", min_value=100.0, value=1600.0, step=50.0)
        sell_price = c7.number_input("Retail Price (PKR)", min_value=100.0, value=3100.0, step=50.0)

        uploaded_pack_photo = st.file_uploader(
            "Or Upload Garment Photo",
            type=["jpg", "jpeg", "png", "webp"],
            key=f"pack_photo_{branch_id}_{rev}",
        )
        challan_no = st.text_input("Supplier Challan / Ref No", value="CH-2026-001")

        st.markdown("**Pack Quantities by Age Group**")
        p_cols = st.columns(4)
        ages = ["2-3Y", "3-4Y", "5-6Y", "7-8Y"]
        pack_qty_by_age = {
            age: p_cols[i].number_input(
                age,
                min_value=0,
                value=2 if i in (1, 2) else 1,
                step=1,
                key=f"pack_{branch_id}_{rev}_{age}",
            )
            for i, age in enumerate(ages)
        }

        if st.form_submit_button("Post Size Pack to Stock", type="primary"):
            if not name.strip():
                st.error("Please enter a Garment Name.")
            else:
                try:
                    final_img = (
                        _save_uploaded_photo(uploaded_pack_photo, style_code.strip() or "PACK")
                        if uploaded_pack_photo
                        else image_path.strip()
                    )
                    ref_no, created_skus = receive_size_pack(
                        branch_id=branch_id,
                        style_code=style_code.strip(),
                        name=name.strip(),
                        color=color.strip(),
                        season=season,
                        image_path=final_img,
                        supplier_ref=challan_no.strip(),
                        cost_price=cost_price,
                        sell_price=sell_price,
                        pack_qty_by_age=pack_qty_by_age,
                    )
                    st.session_state.catalog_rev += 1
                    st.success(f"Posted {ref_no} ({len(created_skus)} SKUs): {', '.join(created_skus)}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not post size pack: {exc}")

elif page == "Returns & Exchanges":
    st.subheader("Returns & Refund Log")
    if not garments:
        st.info("No garments found for this branch.")
    else:
        with st.form("return_form"):
            sku_options = {f"{g['sku']} - {g['name']} ({g['age_group']})": g["id"] for g in garments}
            selected_sku_label = st.selectbox("Garment SKU", list(sku_options.keys()))
            invoice_ref = st.text_input("Original Invoice No", placeholder="INV-...")
            qty = st.number_input("Return Quantity", min_value=1, value=1, step=1)
            gid = sku_options[selected_sku_label]
            default_refund = garments_by_id[gid]["sell_price"] * qty
            refund_amount = st.number_input("Refund Amount (PKR)", min_value=0.0, value=float(default_refund), step=50.0)
            reason = st.text_input("Reason", value="Size exchange")

            if st.form_submit_button("Record Return & Restock", type="primary"):
                try:
                    ret_ref = record_return(
                        branch_id=branch_id,
                        invoice_no=invoice_ref,
                        garment_id=gid,
                        qty=int(qty),
                        refund_amount=refund_amount,
                        reason=reason.strip() or "Return",
                    )
                    st.success(f"Return {ret_ref} recorded and stock restored.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Return failed: {exc}")

    returns_rows = fetch_all(
        """
        SELECT r.id, r.invoice_no, g.sku, g.name, r.qty, r.refund_amount, r.reason, r.created_at
        FROM returns_log r
        LEFT JOIN garments g ON g.id = r.garment_id
        WHERE r.branch_id = ?
        ORDER BY r.id DESC
        """,
        (branch_id,),
    )
    if not returns_rows:
        st.info("No returns recorded for this branch.")
    else:
        for r in returns_rows:
            c1, c2, c3, c4 = st.columns([4, 2, 2, 1])
            label = r["name"] or r["sku"] or "Deleted Item"
            c1.markdown(
                f"**{escape(label)}** (`{escape(r['invoice_no'] or '-')}`) - {escape(r['reason'] or '')}"
            )
            c2.write(f"Qty: {r['qty']}")
            c3.write(f"PKR {r['refund_amount']:,.0f}")
            if c4.button("Delete", key=f"del_ret_{r['id']}"):
                delete_return_entry(r["id"], restock=False)
                st.rerun()

elif page == "Shift / Z-Report":
    st.subheader("Register Shift & Z-Report Reconciliation")
    if not active_shift:
        with st.form("open_shift_form"):
            opening_cash = st.number_input("Opening Drawer Cash (PKR)", min_value=0.0, value=10000.0, step=500.0)
            if st.form_submit_button("Open Register Shift", type="primary"):
                try:
                    shift_no = open_shift(branch_id, opening_cash)
                    st.success(f"Opened shift {shift_no}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not open shift: {exc}")
    else:
        st.info(
            f"Active Shift: **SHF-{active_shift['id']:04d}** - Opened: **{active_shift['opened_at']}** - "
            f"Opening Cash: **PKR {active_shift['opening_cash']:,.0f}**"
        )
        with st.form("close_shift_form"):
            closing_cash = st.number_input("Counted Closing Cash (PKR)", min_value=0.0, value=0.0, step=500.0)
            if st.form_submit_button("Close Shift (Generate Z-Report)", type="primary"):
                try:
                    expected, variance = close_shift(branch_id, closing_cash)
                    st.success(
                        f"Shift closed - Expected: PKR {expected:,.0f} | "
                        f"Counted: PKR {closing_cash:,.0f} | Variance: PKR {variance:,.0f}"
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not close shift: {exc}")

    shifts_hist = fetch_all(
        """
        SELECT id, status, opening_cash, expected_cash, closing_cash, variance, opened_at, closed_at
        FROM shifts
        WHERE branch_id = ?
        ORDER BY id DESC
        """,
        (branch_id,),
    )
    st.dataframe(shifts_hist, width="stretch")

elif page == "Catalog Manager":
    st.subheader("Catalog Manager - Add, Edit & Remove Products")
    tab_add, tab_edit = st.tabs(["Add New Product", "Edit / Remove Existing SKU"])

    with tab_add:
        rev = st.session_state.catalog_rev
        with st.form(f"add_product_form_{branch_id}_{rev}", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            sku = c1.text_input("SKU", value="")
            style_code = c2.text_input("Style Code", value="DRS-201")
            name = c3.text_input("Product Name", value="")

            c4, c5, c6, c7 = st.columns(4)
            age_group = c4.selectbox("Age Group", ["2-3Y", "3-4Y", "4-5Y", "5-6Y", "7-8Y"])
            color = c5.text_input("Color", value="Berry Pink")
            season = c6.selectbox("Season", ["Winter", "Summer", "All"])
            reorder_level = c7.number_input("Reorder Level", min_value=0, value=4, step=1)

            c8, c9, c10 = st.columns(3)
            cost_price = c8.number_input("Cost Price (PKR)", min_value=0.0, value=1800.0, step=50.0)
            sell_price = c9.number_input("Sell Price (PKR)", min_value=0.0, value=3400.0, step=50.0)
            stock_qty = c10.number_input("Opening Stock", min_value=0, value=6, step=1)

            photo_file = st.file_uploader(
                "Upload Product Photo",
                type=["jpg", "jpeg", "png", "webp"],
                key=f"add_photo_{branch_id}_{rev}",
            )
            fallback_path = st.text_input("Or Local Asset Path", value="assets/frock.jpg")

            if st.form_submit_button("Add Product", type="primary"):
                final_sku = sku.strip().upper() or f"KG-{style_code.strip().upper() or 'ITM'}-{branch_id}-{rev+1:02d}"
                final_name = name.strip()
                if not final_name:
                    st.error("Please enter a Product Name.")
                else:
                    try:
                        img_final = (
                            _save_uploaded_photo(photo_file, final_sku)
                            if photo_file
                            else fallback_path.strip()
                        )
                        add_garment(
                            branch_id=branch_id,
                            sku=final_sku,
                            style_code=style_code.strip(),
                            name=final_name,
                            age_group=age_group,
                            color=color.strip(),
                            season=season,
                            image_path=img_final,
                            cost_price=cost_price,
                            sell_price=sell_price,
                            stock_qty=stock_qty,
                            reorder_level=reorder_level,
                        )
                        st.session_state.catalog_rev += 1
                        st.success(f"Added {final_sku} ({final_name}).")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Could not add product: {exc}")

    with tab_edit:
        st.markdown("#### Quick Remove (Live Demo)")
        if garments:
            del_map = {
                f"{g['name']} - {g['sku']} ({g['age_group']}, Stock: {g['stock_qty']})": g["id"]
                for g in garments
            }
            del_col1, del_col2 = st.columns([3, 1])
            del_label = del_col1.selectbox("Pick product to remove immediately", list(del_map.keys()), key="quick_del_sel")
            if del_col2.button("Remove Now", type="secondary", width="stretch", key="quick_del_btn"):
                try:
                    delete_garment(del_map[del_label])
                    st.session_state.catalog_rev += 1
                    st.success("Removed immediately.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not remove product: {exc}")
        st.divider()

        if not garments:
            st.info("No garments in this branch.")
        else:
            sel_label = st.selectbox(
                "Select SKU",
                [f"{g['id']}: {g['sku']} - {g['name']} ({g['age_group']})" for g in garments],
                key="edit_sku_select",
            )
            target = garments_by_id[int(sel_label.split(":")[0])]
            _render_garment_photo(target)
            if target.get("image_path") and st.button("Remove Photo Only", key=f"clr_img_{target['id']}"):
                clear_garment_photo(target["id"])
                st.session_state.catalog_rev += 1
                st.success("Photo removed.")
                st.rerun()

            with st.form("edit_product_form"):
                c1, c2, c3 = st.columns(3)
                e_name = c1.text_input("Name", value=target["name"])
                e_age = c2.selectbox(
                    "Age Group",
                    ["2-3Y", "3-4Y", "4-5Y", "5-6Y", "7-8Y"],
                    index=["2-3Y", "3-4Y", "4-5Y", "5-6Y", "7-8Y"].index(target["age_group"])
                    if target["age_group"] in ["2-3Y", "3-4Y", "4-5Y", "5-6Y", "7-8Y"]
                    else 0,
                )
                e_color = c3.text_input("Color", value=target["color"])

                c4, c5, c6, c7, c8 = st.columns(5)
                e_season = c4.selectbox(
                    "Season",
                    ["Winter", "Summer", "All"],
                    index=["Winter", "Summer", "All"].index(target["season"])
                    if target["season"] in ["Winter", "Summer", "All"]
                    else 0,
                )
                e_cost = c5.number_input("Cost", min_value=0.0, value=float(target["cost_price"]), step=50.0)
                e_sell = c6.number_input("Sell", min_value=0.0, value=float(target["sell_price"]), step=50.0)
                e_stock = c7.number_input("Stock", min_value=0, value=int(target["stock_qty"]), step=1)
                e_reorder = c8.number_input("Reorder", min_value=0, value=int(target["reorder_level"]), step=1)

                e_photo = st.file_uploader("Replace Photo", type=["jpg", "jpeg", "png", "webp"], key="edit_photo")

                col_save, col_del = st.columns(2)
                save_clicked = col_save.form_submit_button("Save Changes", type="primary")
                del_clicked = col_del.form_submit_button("Delete Product")

                if save_clicked:
                    try:
                        new_img = _save_uploaded_photo(e_photo, target["sku"]) if e_photo else None
                        update_garment(
                            garment_id=target["id"],
                            name=e_name,
                            age_group=e_age,
                            color=e_color,
                            season=e_season,
                            cost_price=e_cost,
                            sell_price=e_sell,
                            stock_qty=e_stock,
                            reorder_level=e_reorder,
                            image_path=new_img,
                        )
                        st.session_state.catalog_rev += 1
                        st.success("Product updated.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Update failed: {exc}")

                if del_clicked:
                    try:
                        delete_garment(target["id"])
                        st.session_state.catalog_rev += 1
                        st.success("Product deleted.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

else:
    rows = fetch_all(
        """
        SELECT l.created_at, g.sku, g.age_group, l.change_qty, l.reason, l.ref_no
        FROM stock_ledger l
        JOIN garments g ON g.id = l.garment_id
        WHERE l.branch_id = ?
        ORDER BY l.id DESC
        """,
        (branch_id,),
    )
    st.dataframe(rows, width="stretch")