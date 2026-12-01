import plotly.express as px
import streamlit as st

import db
import ui
from utils import format_inr

ui.setup("Supplier Management", "Coal suppliers and their source locations (15 imported from CA 1).")
summary = db.fetch_df("""
    SELECT sp.supplier_id AS Supplier_ID, sp.supplier_name AS Supplier_Name, sp.source_location AS Source_Location,
           COUNT(s.transaction_id) AS Orders, COALESCE(SUM(s.quantity_tonnes),0) AS Tonnes,
           COALESCE(SUM(s.total_purchase_cost),0) AS Purchase_Cost
    FROM suppliers sp LEFT JOIN sales s ON s.supplier_id = sp.supplier_id
    GROUP BY sp.supplier_id, sp.supplier_name, sp.source_location ORDER BY sp.supplier_id""")
ui.kpis([("Suppliers", len(summary)), ("Source locations", summary.Source_Location.nunique()),
         ("Total Purchases", format_inr(summary.Purchase_Cost.sum())), ("Tonnes Procured", f"{summary.Tonnes.sum():,.0f}")])
ui.master_crud("suppliers", "SELECT supplier_id, supplier_name, source_location FROM suppliers ORDER BY supplier_id", "Suppliers")
ui.section("Procurement by supplier")
c1, c2 = st.columns(2)
c1.plotly_chart(px.bar(summary.sort_values("Purchase_Cost"), x="Purchase_Cost", y="Supplier_Name", orientation="h",
                       title="Purchase cost by supplier", template="plotly_white"), use_container_width=True)
c2.plotly_chart(px.pie(summary.groupby("Source_Location", as_index=False).Tonnes.sum(), names="Source_Location",
                       values="Tonnes", title="Tonnes by source location", template="plotly_white"), use_container_width=True)
st.dataframe(summary, use_container_width=True, hide_index=True)
