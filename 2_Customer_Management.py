import plotly.express as px
import streamlit as st

import db
import ui
from utils import format_inr

ui.setup("Customer Management", "Add, update and review customers (60 imported from CA 1).")
summary = db.fetch_df("""
    SELECT c.customer_id AS Customer_ID, c.customer_name AS Customer_Name, c.customer_type AS Customer_Type,
           c.city AS City, c.state AS State, COUNT(s.transaction_id) AS Orders,
           COALESCE(SUM(s.total_sales),0) AS Total_Sales, COALESCE(SUM(p.outstanding_amount),0) AS Outstanding
    FROM customers c LEFT JOIN sales s ON s.customer_id = c.customer_id
    LEFT JOIN payments p ON p.transaction_id = s.transaction_id
    GROUP BY c.customer_id, c.customer_name, c.customer_type, c.city, c.state ORDER BY c.customer_id""")
ui.kpis([("Customers", f"{len(summary):,}"), ("Total Sales", format_inr(summary.Total_Sales.sum())),
         ("Outstanding", format_inr(summary.Outstanding.sum())), ("States", summary.State.nunique())])
ui.master_crud("customers", "SELECT customer_id, customer_name, customer_type, city, state FROM customers ORDER BY customer_id", "Customers")
ui.section("Customer performance")
c1, c2 = st.columns(2)
top = summary.nlargest(10, "Total_Sales")
c1.plotly_chart(px.bar(top, x="Total_Sales", y="Customer_Name", orientation="h", title="Top 10 customers by sales",
                       template="plotly_white").update_yaxes(autorange="reversed"), use_container_width=True)
c2.plotly_chart(px.pie(summary.groupby("Customer_Type", as_index=False).Total_Sales.sum(), names="Customer_Type",
                       values="Total_Sales", title="Sales by customer type", template="plotly_white"), use_container_width=True)
st.dataframe(summary, use_container_width=True, hide_index=True)
