"""SP Enterprises - Live Business Management System (CA 2).  Run:  streamlit run app.py

Sidebar navigation. The CA 1 Business Analytics Dashboard is kept intact in dashboard.py and is the
home page; the management modules live in pages/.
"""
import streamlit as st

st.set_page_config(page_title="SP Enterprises — Live Management System", page_icon="⛏️",
                   layout="wide", initial_sidebar_state="expanded")

nav = st.navigation({
    "Overview": [st.Page("dashboard.py", title="Management Dashboard", icon="📊", default=True)],
    "Operations": [
        st.Page("pages/1_Sales_Management.py", title="Sales Management", icon="💰"),
        st.Page("pages/2_Customer_Management.py", title="Customer Management", icon="👥"),
        st.Page("pages/3_Supplier_Management.py", title="Supplier Management", icon="🏭"),
        st.Page("pages/4_Coal_Inventory.py", title="Coal Inventory", icon="⛏️"),
        st.Page("pages/5_Payment_Management.py", title="Payment Management", icon="💳"),
        st.Page("pages/6_Transportation.py", title="Transportation", icon="🚚"),
    ],
    "Analytics": [st.Page("pages/7_Reports_Analytics.py", title="Reports & Analytics", icon="📈")],
})
with st.sidebar:
    st.caption("SP Enterprises · Coal Trading, Bihar & Jharkhand")
nav.run()
