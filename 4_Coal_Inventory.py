import plotly.express as px
import streamlit as st

import db
import ui

ui.setup("Coal Inventory Management", "Coal product catalogue (type, grade, quality) and volumes handled.")
st.info("The CA 1 dataset records purchases and sales per transaction but **no stock-on-hand or opening balances**, "
        "so this module manages the coal product catalogue and volumes traded. A stock ledger would be an additional design requirement.")
summary = db.fetch_df("""
    SELECT cp.coal_id AS Coal_ID, cp.coal_type AS Coal_Type, cp.coal_grade AS Coal_Grade, cp.gcv AS GCV,
           cp.ash_percent AS Ash_Pct, cp.moisture_percent AS Moisture_Pct, cp.sulphur_percent AS Sulphur_Pct,
           COUNT(s.transaction_id) AS Orders, COALESCE(SUM(s.quantity_tonnes),0) AS Tonnes_Traded,
           COALESCE(SUM(s.total_sales),0) AS Sales, COALESCE(SUM(s.gross_profit),0) AS Gross_Profit
    FROM coal_products cp LEFT JOIN sales s ON s.coal_id = cp.coal_id
    GROUP BY cp.coal_id, cp.coal_type, cp.coal_grade, cp.gcv, cp.ash_percent, cp.moisture_percent, cp.sulphur_percent
    ORDER BY cp.coal_id""")
summary["Product"] = summary.Coal_Type + " " + summary.Coal_Grade
ui.kpis([("Coal products", len(summary)), ("Coal types", summary.Coal_Type.nunique()),
         ("Tonnes traded", f"{summary.Tonnes_Traded.sum():,.0f}"), ("Avg GCV", f"{summary.GCV.mean():,.0f}")])
ui.master_crud("coal_products", "SELECT coal_id, coal_type, coal_grade, gcv, ash_percent, moisture_percent, sulphur_percent FROM coal_products ORDER BY coal_id", "Coal products")
ui.section("Volumes and quality")
c1, c2 = st.columns(2)
c1.plotly_chart(px.bar(summary, x="Product", y="Tonnes_Traded", title="Tonnes traded by product", template="plotly_white"), use_container_width=True)
c2.plotly_chart(px.scatter(summary, x="GCV", y="Ash_Pct", size="Tonnes_Traded", color="Product", title="GCV vs ash % (bubble = tonnes)",
                           template="plotly_white"), use_container_width=True)
st.dataframe(summary.drop(columns="Product"), use_container_width=True, hide_index=True)
