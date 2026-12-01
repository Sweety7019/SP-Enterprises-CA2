import plotly.express as px
import streamlit as st

import crud
import db
import ui
from utils import format_inr

ui.setup("Transportation Management", "Transporters, trips (vehicle, distance, cost) and logistics efficiency.")
df = db.load_data()
trips = df[df.Distance_KM > 0].copy()
trips["Cost_per_Tonne_KM"] = trips.Transport_Cost / (trips.Quantity_Tonnes * trips.Distance_KM)
ui.kpis([("Transport cost", format_inr(df.Transport_Cost.sum())), ("Avg distance", f"{df.Distance_KM.mean():,.0f} km"),
         ("Transporters", df.Transporter_ID.nunique()), ("Avg cost / tonne-km", f"₹{trips.Cost_per_Tonne_KM.mean():,.2f}")])
st.markdown("#### Transporters")
ui.master_crud("transporters", "SELECT transporter_id, transporter_name FROM transporters ORDER BY transporter_id", "Transporters")
ui.section("Trip records")
c1, c2 = st.columns([2, 3])
tr = c1.multiselect("Transporter", sorted(df.Transporter_Name.dropna().unique()))
term = c2.text_input("Search vehicle / transaction / customer", key="trip_search")
v = df[df.Transporter_Name.isin(tr)] if tr else df
cols = ["Transaction_ID", "Invoice_Date", "Customer_Name", "Transporter_Name", "Vehicle_No", "Distance_KM", "Transport_Cost", "Order_Status"]
st.dataframe(ui.search_df(v[cols], term), use_container_width=True, hide_index=True)
with st.expander("✏️ Edit a trip's transport details (gross profit is recalculated automatically)"):
    tid = st.selectbox("Transaction", df.sort_values("Transaction_ID").Transaction_ID.tolist(), key="trip_tid")
    s = crud.get_sale(tid)
    tdf = db.fetch_df("SELECT transporter_id, transporter_name FROM transporters ORDER BY transporter_id")
    ids = tdf.transporter_id.tolist()
    e1, e2, e3, e4 = st.columns(4)
    trn = e1.selectbox("Transporter", ids, index=ids.index(s["transporter_id"]), key=f"tt_{tid}",
                       format_func=lambda i: tdf.set_index("transporter_id").at[i, "transporter_name"])
    veh = e2.text_input("Vehicle no.", value=s["vehicle_no"], key=f"tv_{tid}")
    dist = e3.number_input("Distance (km)", min_value=0, value=int(s["distance_km"]), key=f"td_{tid}")
    cost = e4.number_input("Transport cost (₹)", min_value=0.0, value=float(s["transport_cost"]), step=100.0, key=f"tc_{tid}")
    if st.button("Save trip", type="primary", key=f"ts_{tid}"):
        ok, msg = crud.update_trip(tid, veh, int(dist), cost, trn)
        ui.flash(ok, msg)
        st.rerun()
ui.section("Logistics analysis")
c1, c2 = st.columns(2)
c1.plotly_chart(px.scatter(trips, x="Distance_KM", y="Transport_Cost", color="Transporter_Name", title="Distance vs transport cost",
                           template="plotly_white", opacity=.7), use_container_width=True)
c2.plotly_chart(px.bar(df.groupby("Transporter_Name", as_index=False).Transport_Cost.sum().sort_values("Transport_Cost"),
                       x="Transport_Cost", y="Transporter_Name", orientation="h", title="Transport cost by transporter",
                       template="plotly_white"), use_container_width=True)
