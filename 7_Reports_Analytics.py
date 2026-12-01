import plotly.express as px
import streamlit as st

import db
import ui
from utils import build_insights, format_inr

ui.setup("Business Reports & Analytics", "Management reports computed live from MySQL, with CSV export.")
df = db.load_data()
dmin, dmax = df.Invoice_Date.min().date(), df.Invoice_Date.max().date()
rng = st.date_input("Invoice date range", value=(dmin, dmax), min_value=dmin, max_value=dmax)
if isinstance(rng, tuple) and len(rng) == 2:
    df = df[df.Invoice_Date.dt.date.between(*rng)]
if df.empty:
    st.info("No transactions in the selected range.")
    st.stop()
collected_pct = df.Amount_Paid.sum() / df.Total_Sales.sum() * 100
ui.kpis([("Total Sales", format_inr(df.Total_Sales.sum())), ("Gross Profit", format_inr(df.Gross_Profit.sum())),
         ("Collection rate", f"{collected_pct:.1f}%"), ("Outstanding", format_inr(df.Outstanding_Amount.sum()))])
ins = build_insights(df)
ui.section("Key findings (calculated live)")
c = st.columns(3)
for col, (title, key) in zip(c * 2, [("Top coal type by sales", "top_coal_sales"), ("Top state by sales", "top_state_sales"),
                                     ("Top customer", "top_customer"), ("Top supplier by purchases", "top_supplier_cost"),
                                     ("Best sales month", "top_sales_month"), ("Highest transport cost", "top_transporter_cost")]):
    label, val = ins[key]
    col.metric(title, label or "n/a", format_inr(val) if val is not None else None)
tabs = st.tabs(["Sales", "Customers", "Profitability", "Collections"])
with tabs[0]:
    m = df.groupby(["Invoice_Month"], as_index=False)[["Total_Sales", "Gross_Profit"]].sum()
    st.plotly_chart(px.line(m, x="Invoice_Month", y=["Total_Sales", "Gross_Profit"], markers=True, title="Monthly sales & profit", template="plotly_white"), use_container_width=True)
    st.plotly_chart(px.bar(df.groupby(["Customer_State", "Coal_Type"], as_index=False).Total_Sales.sum(), x="Customer_State", y="Total_Sales",
                           color="Coal_Type", barmode="group", title="Sales by state and coal type", template="plotly_white"), use_container_width=True)
with tabs[1]:
    cu = df.groupby(["Customer_ID", "Customer_Name", "Customer_Type"], as_index=False).agg(Orders=("Transaction_ID", "count"),
        Sales=("Total_Sales", "sum"), Profit=("Gross_Profit", "sum"), Outstanding=("Outstanding_Amount", "sum")).sort_values("Sales", ascending=False)
    st.dataframe(cu, use_container_width=True, hide_index=True)
    st.download_button("⬇ Customer report (CSV)", cu.to_csv(index=False).encode(), "customer_report.csv", "text/csv")
with tabs[2]:
    g = df.groupby(["Coal_Type", "Coal_Grade"], as_index=False).agg(Sales=("Total_Sales", "sum"), Profit=("Gross_Profit", "sum"), Margin=("Profit_Margin_Percent", "mean"))
    st.plotly_chart(px.bar(g, x="Coal_Grade", y="Profit", color="Coal_Type", title="Gross profit by coal grade", template="plotly_white"), use_container_width=True)
    st.dataframe(g, use_container_width=True, hide_index=True)
with tabs[3]:
    o = df[df.Outstanding_Amount > 0].groupby("Customer_Name", as_index=False).Outstanding_Amount.sum().nlargest(15, "Outstanding_Amount")
    st.plotly_chart(px.bar(o, x="Outstanding_Amount", y="Customer_Name", orientation="h", title="Top 15 customers by outstanding amount", template="plotly_white").update_yaxes(autorange="reversed"), use_container_width=True)
    st.caption("Note: the CA 1 data carries the full invoice value as 'outstanding' for the 18 Cancelled orders; this is preserved as in CA 1.")
