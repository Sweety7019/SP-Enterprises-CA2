import plotly.express as px
import streamlit as st

import crud
import db
import ui
from utils import format_inr
from validators import PAYMENT_STATUSES, PAYMENT_TERMS

ui.setup("Payment Management", "Track collections and record payments against sales.")
df = db.load_data()
ui.kpis([("Total Sales", format_inr(df.Total_Sales.sum())), ("Collected", format_inr(df.Amount_Paid.sum())),
         ("Outstanding", format_inr(df.Outstanding_Amount.sum())),
         ("Overdue", format_inr(df[df.Payment_Status == "Overdue"].Outstanding_Amount.sum()))])
tab_view, tab_rec = st.tabs(["📋 View & Filter", "✏️ Record / Update Payment"])
with tab_view:
    c1, c2, c3 = st.columns([2, 2, 3])
    sts = c1.multiselect("Payment status", PAYMENT_STATUSES, default=PAYMENT_STATUSES)
    terms = c2.multiselect("Payment terms", PAYMENT_TERMS, default=PAYMENT_TERMS)
    term = c3.text_input("Search customer / invoice / transaction")
    v = df[df.Payment_Status.isin(sts) & df.Payment_Terms.isin(terms)]
    cols = ["Transaction_ID", "Invoice_No", "Customer_Name", "Total_Sales", "Amount_Paid", "Outstanding_Amount", "Payment_Terms", "Payment_Status", "Payment_Date"]
    v = ui.search_df(v[cols], term)
    st.caption(f"{len(v):,} payments")
    st.dataframe(v, use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(df.groupby("Payment_Status", as_index=False)[["Amount_Paid", "Outstanding_Amount"]].sum(), x="Payment_Status",
                           y=["Amount_Paid", "Outstanding_Amount"], barmode="group", title="Collected vs outstanding by status",
                           template="plotly_white"), use_container_width=True)
with tab_rec:
    st.caption("A payment record is created automatically with each sale (Sales Management → Add). Here you record money received or change terms/status.")
    pool = df.sort_values("Transaction_ID")
    tid = st.selectbox("Select transaction", pool.Transaction_ID.tolist(), key="pay_tid",
                       format_func=lambda t: f"{t} — {pool.set_index('Transaction_ID').at[t, 'Customer_Name']} — {pool.set_index('Transaction_ID').at[t, 'Payment_Status']}")
    s = crud.get_sale(tid)
    st.write(f"**Total sales:** ₹{float(s['total_sales']):,.2f} &nbsp; | &nbsp; **Order status:** {s['order_status']} &nbsp; | &nbsp; **Invoice date:** {s['invoice_date']}")
    c1, c2, c3 = st.columns(3)
    t_new = c1.selectbox("Payment terms", PAYMENT_TERMS, index=PAYMENT_TERMS.index(s["payment_terms"]), key=f"pt_{tid}")
    st_new = c2.selectbox("Payment status", PAYMENT_STATUSES, index=PAYMENT_STATUSES.index(s["payment_status"]), key=f"ps_{tid}")
    paid = c3.number_input("Amount paid (₹)", min_value=0.0, value=float(s["amount_paid"]), step=1000.0, key=f"pa_{tid}")
    has_date = st.checkbox("Payment received on a date", value=s["payment_date"] is not None, key=f"hd_{tid}")
    pdate = st.date_input("Payment date", value=s["payment_date"] or s["invoice_date"], key=f"pd_{tid}", disabled=not has_date)
    st.write(f"Outstanding after this update: **₹{float(s['total_sales']) - paid:,.2f}**")
    if st.button("Save payment", type="primary", key=f"save_{tid}"):
        ok, msg = crud.update_payment(tid, t_new, paid, st_new, pdate if has_date else None)
        ui.flash(ok, msg)
        st.rerun()
