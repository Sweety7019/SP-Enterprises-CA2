"""Database access for SP Enterprises (extended from CA 1).

CA 1 behaviour is preserved: `get_engine()` and `load_data()` keep their names and the
DataFrame keeps the original 37 CA 1 column names. In CA 2 the data is read from the view
`v_sales_clean`, which joins the normalised tables, so every CRUD change shows up in the dashboard.
"""
from decimal import Decimal

import pandas as pd
import streamlit as st
from sqlalchemy import text

import config

TABLE_NAME = "v_sales_clean"
DATE_COLUMNS = ["Invoice_Date", "Dispatch_Date", "Delivery_Date", "Payment_Date"]
NUMERIC_COLUMNS = [
    "GCV", "Ash_Percent", "Moisture_Percent", "Sulphur_Percent", "Quantity_Tonnes",
    "Purchase_Rate_Per_Tonne", "Selling_Rate_Per_Tonne", "Total_Purchase_Cost", "Total_Sales",
    "Distance_KM", "Transport_Cost", "Gross_Profit", "Profit_Margin_Percent", "Amount_Paid",
    "Outstanding_Amount",
]
TEXT_COLUMNS = [
    "Customer_Name", "Customer_Type", "Customer_City", "Customer_State", "Supplier_Name",
    "Source_Location", "Coal_Type", "Coal_Grade", "Transporter_Name", "Order_Status",
    "Payment_Terms", "Payment_Status", "Vehicle_No", "Invoice_No",
]


@st.cache_resource(show_spinner=False)
def get_engine():
    return config.make_engine()


@st.cache_data(ttl=300, show_spinner="Loading data from MySQL...")
def load_data() -> pd.DataFrame:
    df = pd.read_sql(text(f"SELECT * FROM {TABLE_NAME}"), get_engine())
    for col in DATE_COLUMNS:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in TEXT_COLUMNS:
        df[col] = df[col].astype("string").str.strip()
    df["Invoice_Month"] = df["Invoice_Date"].dt.to_period("M").dt.to_timestamp()
    df["Invoice_Month_Label"] = df["Invoice_Date"].dt.strftime("%b %Y")
    return df


def clear_cache():
    """Called after every successful write so all pages show the new data immediately."""
    load_data.clear()


def fetch_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Uncached, parameterised read (used by the CRUD pages so edits appear instantly)."""
    df = pd.read_sql(text(sql), get_engine(), params=params or {})
    for col in df.columns:                      # MySQL DECIMAL arrives as Decimal -> float for charts/maths
        if df[col].dtype == object and df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df
