from datetime import date

import streamlit as st

import crud
import db
import ui
from utils import format_inr
from validators import (ORDER_STATUSES, PAYMENT_STATUSES, PAYMENT_TERMS, compute_financials)

ui.setup("Sales Management", "Create, view, update and delete sales transactions (with their payment records) in MySQL.")
df = db.load_data()
ui.kpis([("Transactions", f"{len(df):,}"), ("Total Sales", format_inr(df.Total_Sales.sum())),
         ("Gross Profit", format_inr(df.Gross_Profit.sum())), ("Tonnes Sold", f"{df.Quantity_Tonnes.sum():,.0f}")])

cust = db.fetch_df("SELECT customer_id, customer_name FROM customers ORDER BY customer_id").set_index("customer_id").customer_name
sup = db.fetch_df("SELECT supplier_id, supplier_name FROM suppliers ORDER BY supplier_id").set_index("supplier_id").supplier_name
trn = db.fetch_df("SELECT transporter_id, transporter_name FROM transporters ORDER BY transporter_id").set_index("transporter_id").transporter_name
coal = db.fetch_df("SELECT coal_id, CONCAT(coal_type,' ',coal_grade,' (GCV ',gcv,')') AS label FROM coal_products ORDER BY coal_id").set_index("coal_id").label


def pick(label, series, current, key):
    ids = series.index.tolist()
    return st.selectbox(label, ids, index=ids.index(current) if current in ids else 0, format_func=lambda i: f"{series[i]}", key=key)


def sale_form(k, d):
    """Plain widgets (not st.form) so the calculated totals update live as the user types."""
    d = d or {}
    c1, c2, c3, c4 = st.columns(4)
    out = {"customer_id": pick("Customer", cust, d.get("customer_id"), f"{k}_cu"),
           "supplier_id": pick("Supplier", sup, d.get("supplier_id"), f"{k}_su"),
           "coal_id": pick("Coal product", coal, d.get("coal_id"), f"{k}_co"),
           "transporter_id": pick("Transporter", trn, d.get("transporter_id"), f"{k}_tr")}
    out["invoice_date"] = c1.date_input("Invoice date", value=d.get("invoice_date") or date.today(), key=f"{k}_id")
    out["invoice_no"] = c2.text_input("Invoice no. (blank = auto)" if not d else "Invoice no.", value=d.get("invoice_no", ""), key=f"{k}_in")
    out["vehicle_no"] = c3.text_input("Vehicle no.", value=d.get("vehicle_no", ""), placeholder="JH12AB3646", key=f"{k}_vn")
    out["order_status"] = c4.selectbox("Order status", ORDER_STATUSES, index=ORDER_STATUSES.index(d.get("order_status", "Delivered")), key=f"{k}_os")
    q1, q2, q3, q4 = st.columns(4)
    out["quantity_tonnes"] = q1.number_input("Quantity (tonnes)", min_value=0.0, value=float(d.get("quantity_tonnes", 0.0)), step=1.0, key=f"{k}_q")
    out["purchase_rate_per_tonne"] = q2.number_input("Purchase rate (₹/t)", min_value=0.0, value=float(d.get("purchase_rate_per_tonne", 0.0)), step=10.0, key=f"{k}_pr")
    out["selling_rate_per_tonne"] = q3.number_input("Selling rate (₹/t)", min_value=0.0, value=float(d.get("selling_rate_per_tonne", 0.0)), step=10.0, key=f"{k}_sr")
    out["distance_km"] = int(q4.number_input("Distance (km)", min_value=0, value=int(d.get("distance_km", 0)), key=f"{k}_km"))
    t1, t2, t3, t4 = st.columns(4)
    out["transport_cost"] = t1.number_input("Transport cost (₹)", min_value=0.0, value=float(d.get("transport_cost", 0.0)), step=100.0, key=f"{k}_tc")
    out["dispatch_date"] = t2.date_input("Dispatch date", value=d.get("dispatch_date") or date.today(), key=f"{k}_dd")
    deliv_on = t3.checkbox("Has delivery date", value=d.get("delivery_date") is not None if d else True, key=f"{k}_dh")
    out["delivery_date"] = t4.date_input("Delivery date", value=d.get("delivery_date") or date.today(), key=f"{k}_dl", disabled=not deliv_on) if deliv_on else None
    p1, p2, p3, p4 = st.columns(4)
    out["payment_terms"] = p1.selectbox("Payment terms", PAYMENT_TERMS, index=PAYMENT_TERMS.index(d.get("payment_terms", "30 Days")), key=f"{k}_pt")
    out["payment_status"] = p2.selectbox("Payment status", PAYMENT_STATUSES, index=PAYMENT_STATUSES.index(d.get("payment_status", "Pending")), key=f"{k}_ps")
    out["amount_paid"] = p3.number_input("Amount paid (₹)", min_value=0.0, value=float(d.get("amount_paid", 0.0)), step=1000.0, key=f"{k}_ap")
    pay_on = p4.checkbox("Has payment date", value=d.get("payment_date") is not None, key=f"{k}_ph")
    out["payment_date"] = st.date_input("Payment date", value=d.get("payment_date") or date.today(), key=f"{k}_pd") if pay_on else None
    fin = compute_financials(out["quantity_tonnes"], out["purchase_rate_per_tonne"], out["selling_rate_per_tonne"], out["transport_cost"], out["amount_paid"])
    st.info(f"**Calculated automatically** — Total purchase ₹{fin['total_purchase_cost']:,.2f} · Total sales ₹{fin['total_sales']:,.2f} · "
            f"Gross profit ₹{fin['gross_profit']:,.2f} · Margin {fin['profit_margin_percent']}% · Outstanding ₹{fin['outstanding_amount']:,.2f}")
    return out


tab_view, tab_add, tab_edit, tab_del = st.tabs(["📋 View & Search", "➕ Add Sale", "✏️ Edit Sale", "🗑️ Delete Sale"])

with tab_view:
    f1, f2, f3, f4 = st.columns([3, 2, 2, 2])
    term = f1.text_input("Search", placeholder="Transaction, invoice, customer, vehicle...")
    cs = f2.multiselect("Customer state", sorted(df.Customer_State.dropna().unique()))
    os_ = f3.multiselect("Order status", ORDER_STATUSES)
    ps = f4.multiselect("Payment status", PAYMENT_STATUSES)
    dmin, dmax = df.Invoice_Date.min().date(), df.Invoice_Date.max().date()
    rng = st.date_input("Invoice date range", value=(dmin, dmax), min_value=dmin, max_value=dmax)
    v = df
    if cs: v = v[v.Customer_State.isin(cs)]
    if os_: v = v[v.Order_Status.isin(os_)]
    if ps: v = v[v.Payment_Status.isin(ps)]
    if isinstance(rng, tuple) and len(rng) == 2:
        v = v[v.Invoice_Date.dt.date.between(*rng)]
    cols = ["Transaction_ID", "Invoice_No", "Invoice_Date", "Customer_Name", "Coal_Type", "Coal_Grade", "Quantity_Tonnes", "Total_Sales",
            "Gross_Profit", "Order_Status", "Payment_Status", "Outstanding_Amount"]
    v = ui.search_df(v[cols], term).sort_values("Transaction_ID")
    st.caption(f"{len(v):,} of {len(df):,} transactions")
    st.dataframe(v, use_container_width=True, hide_index=True)
    st.download_button("⬇ Download these rows (CSV)", v.to_csv(index=False).encode("utf-8"), "sales_filtered.csv", "text/csv")

with tab_add:
    st.caption("Totals, gross profit, margin and outstanding amount are calculated for you. Transaction ID is generated automatically.")
    new = sale_form("add", None)
    if st.button("Create sale", type="primary", key="add_btn"):
        ok, msg = crud.create_sale(new)
        ui.flash(ok, msg)
        if ok:
            for key in [k for k in st.session_state if str(k).startswith("add_")]:
                del st.session_state[key]
        st.rerun()

with tab_edit:
    tids = df.sort_values("Transaction_ID").Transaction_ID.tolist()
    names = df.set_index("Transaction_ID")
    tid = st.selectbox("Select transaction", tids, key="edit_tid",
                       format_func=lambda t: f"{t} — {names.at[t, 'Invoice_No']} — {names.at[t, 'Customer_Name']}")
    cur = crud.get_sale(tid)
    if cur:
        upd = sale_form(f"edit_{tid}", cur)
        if st.button("Save changes", type="primary", key=f"edit_btn_{tid}"):
            ok, msg = crud.update_sale(tid, upd)
            ui.flash(ok, msg)
            st.rerun()

with tab_del:
    tid = st.selectbox("Select transaction to delete", tids, key="del_tid",
                       format_func=lambda t: f"{t} — {names.at[t, 'Invoice_No']} — {names.at[t, 'Customer_Name']}")
    r = names.loc[tid]
    st.warning(f"You are about to delete **{tid}** ({r.Invoice_No}, {r.Customer_Name}, ₹{r.Total_Sales:,.0f}) together with its payment record.")
    ok_box = st.checkbox("I understand this cannot be undone.", key=f"del_ok_{tid}")
    if st.button("Delete sale", type="primary", disabled=not ok_box, key="del_btn"):
        ok, msg = crud.delete_sale(tid)
        ui.flash(ok, msg)
        st.rerun()
