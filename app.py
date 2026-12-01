import streamlit as st
import pandas as pd
import sqlite3
from pathlib import Path
from datetime import date
import plotly.express as px

st.set_page_config(page_title="SP Enterprises | Management System", page_icon="⛏️", layout="wide")
DB = Path(__file__).with_name("sp_enterprises.db")

def conn():
    return sqlite3.connect(DB, check_same_thread=False)

def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_date TEXT, customer_name TEXT, customer_state TEXT,
            customer_city TEXT, coal_type TEXT, coal_grade TEXT,
            quantity_tonnes REAL, unit_price REAL, total_sales REAL,
            gross_profit REAL, payment_status TEXT, order_status TEXT
        )""")
        count = c.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
        if count == 0:
            rows = [
                ("2026-01-05","Sharma Industries","Bihar","Patna","Thermal Coal","GCV 5000",120,5200,624000,78000,"Paid","Delivered"),
                ("2026-01-12","Eastern Cement","Jharkhand","Ranchi","Coking Coal","GCV 6000",85,7100,603500,92500,"Pending","Delivered"),
                ("2026-02-03","Bharat Steel","Jharkhand","Dhanbad","Coking Coal","GCV 6500",150,7600,1140000,165000,"Partial","In Transit"),
                ("2026-02-18","Patna Power","Bihar","Patna","Thermal Coal","GCV 5500",200,5800,1160000,140000,"Paid","Delivered"),
                ("2026-03-07","North Brickworks","Bihar","Gaya","Industrial Coal","GCV 4500",65,4300,279500,38000,"Pending","Processing"),
                ("2026-03-19","Jharkhand Metals","Jharkhand","Bokaro","Coking Coal","GCV 6000",110,7350,808500,121000,"Paid","Delivered"),
                ("2026-04-02","River Cement","Bihar","Bhagalpur","Thermal Coal","GCV 5000",95,5400,513000,66500,"Partial","In Transit"),
                ("2026-04-21","Mineral Works","Jharkhand","Dhanbad","Industrial Coal","GCV 4800",75,4600,345000,49000,"Paid","Delivered"),
            ]
            c.executemany("""INSERT INTO sales
                (invoice_date,customer_name,customer_state,customer_city,coal_type,coal_grade,
                 quantity_tonnes,unit_price,total_sales,gross_profit,payment_status,order_status)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
init_db()

def load():
    return pd.read_sql_query("SELECT * FROM sales ORDER BY invoice_date DESC, id DESC", conn())

def money(x):
    return f"₹{x:,.0f}"

st.markdown("""
<style>
.stApp {background:#101010;color:#f4ebd0}
[data-testid="stSidebar"]{background:#080808}
h1,h2,h3,p,label{color:#f4ebd0}
div[data-testid="stMetric"]{background:#1b1b1b;border:1px solid #665528;padding:14px;border-radius:12px}
.stButton>button{background:#d4af37;color:#101010;border:0;font-weight:700}
</style>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## ⛏️ SP ENTERPRISES")
    st.caption("Coal Trading · Bihar & Jharkhand")
    page = st.radio("Navigation", ["Dashboard","Sales Management","Customer Management","Inventory & Operations","Reports & Analytics"])
    st.markdown("---")
    st.caption("Academic Business Intelligence Project")

df = load()
st.title("SP Enterprises — " + page)

if page == "Dashboard":
    st.caption("Live management overview · Data stored in the app database")
    total = df.total_sales.sum() if not df.empty else 0
    profit = df.gross_profit.sum() if not df.empty else 0
    qty = df.quantity_tonnes.sum() if not df.empty else 0
    outstanding = df.loc[df.payment_status != "Paid","total_sales"].sum() if not df.empty else 0
    a,b,c,d = st.columns(4)
    a.metric("Total Sales", money(total))
    b.metric("Gross Profit", money(profit))
    c.metric("Quantity Sold", f"{qty:,.1f} tonnes")
    d.metric("Unpaid / Partial Sales", money(outstanding))
    if df.empty:
        st.info("No sales records yet. Add a record in Sales Management.")
    else:
        left,right = st.columns(2)
        with left:
            by_month = df.assign(month=pd.to_datetime(df.invoice_date).dt.strftime("%b %Y")).groupby("month",as_index=False).total_sales.sum()
            st.plotly_chart(px.bar(by_month,x="month",y="total_sales",title="Sales by Month",template="plotly_dark",color_discrete_sequence=["#D4AF37"]),use_container_width=True)
        with right:
            by_coal = df.groupby("coal_type",as_index=False).total_sales.sum()
            st.plotly_chart(px.pie(by_coal,names="coal_type",values="total_sales",title="Sales by Coal Type",template="plotly_dark"),use_container_width=True)
        st.subheader("Recent Sales")
        st.dataframe(df.head(10),use_container_width=True,hide_index=True)

elif page == "Sales Management":
    st.subheader("Add a new sales transaction")
    with st.form("add_sale",clear_on_submit=True):
        c1,c2,c3 = st.columns(3)
        invoice = c1.date_input("Invoice date",date.today())
        customer = c2.text_input("Customer name")
        state = c3.selectbox("State",["Bihar","Jharkhand","Other"])
        city = c1.text_input("City")
        coal = c2.selectbox("Coal type",["Thermal Coal","Coking Coal","Industrial Coal","Other"])
        grade = c3.text_input("Coal grade", "GCV 5000")
        qty = c1.number_input("Quantity (tonnes)",min_value=0.0,step=1.0)
        price = c2.number_input("Unit price (₹/tonne)",min_value=0.0,step=100.0)
        profit = c3.number_input("Gross profit (₹)",min_value=0.0,step=1000.0)
        pay = c1.selectbox("Payment status",["Paid","Pending","Partial"])
        order = c2.selectbox("Order status",["Processing","In Transit","Delivered","Cancelled"])
        submitted = st.form_submit_button("Save Sales Record")
        if submitted:
            if not customer.strip() or qty <= 0 or price <= 0:
                st.error("Enter customer name, quantity and unit price greater than zero.")
            else:
                with conn() as db:
                    db.execute("""INSERT INTO sales
                    (invoice_date,customer_name,customer_state,customer_city,coal_type,coal_grade,
                    quantity_tonnes,unit_price,total_sales,gross_profit,payment_status,order_status)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (str(invoice),customer.strip(),state,city.strip(),coal,grade.strip(),qty,price,qty*price,profit,pay,order))
                st.success("Sales record saved successfully.")
                st.rerun()
    st.divider()
    st.subheader("Existing sales records")
    st.dataframe(df,use_container_width=True,hide_index=True)
    if not df.empty:
        ids = df.id.tolist()
        selected = st.selectbox("Select record ID to delete",ids)
        if st.button("Delete selected record"):
            with conn() as db: db.execute("DELETE FROM sales WHERE id=?",(int(selected),))
            st.success("Record deleted.")
            st.rerun()

elif page == "Customer Management":
    st.subheader("Customer directory")
    if df.empty:
        st.info("Customer records will appear after sales are added.")
    else:
        customers = df.groupby(["customer_name","customer_state","customer_city"],as_index=False).agg(
            Transactions=("id","count"), Total_Sales=("total_sales","sum"), Gross_Profit=("gross_profit","sum"))
        st.dataframe(customers.sort_values("Total_Sales",ascending=False),use_container_width=True,hide_index=True)
        st.metric("Unique customers",df.customer_name.nunique())

elif page == "Inventory & Operations":
    st.subheader("Coal inventory & order operations")
    if df.empty:
        st.info("No operational records yet.")
    else:
        inv = df.groupby(["coal_type","coal_grade"],as_index=False).agg(
            Quantity_Sold=("quantity_tonnes","sum"), Sales_Value=("total_sales","sum"))
        st.dataframe(inv,use_container_width=True,hide_index=True)
        st.subheader("Order status")
        st.plotly_chart(px.histogram(df,x="order_status",color="order_status",title="Orders by status",template="plotly_dark"),use_container_width=True)

elif page == "Reports & Analytics":
    st.subheader("Business reports")
    if df.empty:
        st.info("Add sales records to generate reports.")
    else:
        state = df.groupby("customer_state",as_index=False).total_sales.sum().sort_values("total_sales",ascending=False)
        coal = df.groupby("coal_type",as_index=False).agg(Sales=("total_sales","sum"),Profit=("gross_profit","sum"))
        st.plotly_chart(px.bar(state,x="customer_state",y="total_sales",title="Sales by State",template="plotly_dark",color_discrete_sequence=["#D4AF37"]),use_container_width=True)
        st.dataframe(coal,use_container_width=True,hide_index=True)
        st.download_button("Download sales report (CSV)",df.to_csv(index=False).encode("utf-8"),"sp_enterprises_sales_report.csv","text/csv")
        st.download_button("Download full data (Excel)",df.to_csv(index=False).encode("utf-8"),"sp_enterprises_data.csv","text/csv")

st.caption("SP Enterprises · Academic Business Intelligence Management System")
