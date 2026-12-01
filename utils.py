"""Formatting and dynamic business-insight helpers for the dashboard.

None of the functions here contain any hard-coded business results --
every number and label is computed from whatever DataFrame is passed in
(which, in app.py, is always the *currently filtered* data).
"""

import pandas as pd


def format_inr(value, decimals: int = 2) -> str:
    """Format a number as Indian currency using Cr / L / K shorthand.

    Examples: 125000 -> '₹1.25 L', 24000000 -> '₹2.40 Cr'
    """
    if value is None or pd.isna(value):
        return "₹0"
    value = float(value)
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1e7:
        return f"{sign}₹{value / 1e7:.{decimals}f} Cr"
    if value >= 1e5:
        return f"{sign}₹{value / 1e5:.{decimals}f} L"
    if value >= 1e3:
        return f"{sign}₹{value / 1e3:.{decimals}f} K"
    return f"{sign}₹{value:,.0f}"


def format_number(value, decimals: int = 0) -> str:
    """Format a plain number with thousands separators."""
    if value is None or pd.isna(value):
        return "0"
    return f"{value:,.{decimals}f}"


def safe_top(df: pd.DataFrame, group_col: str, value_col: str, agg: str = "sum"):
    """Return (label, value) for the top group by an aggregated value.

    Returns (None, None) if the data / columns are missing or empty, so
    callers can skip rendering a card instead of crashing.
    """
    if df.empty or group_col not in df.columns or value_col not in df.columns:
        return None, None
    grouped = df.groupby(group_col, dropna=True)[value_col].agg(agg).dropna()
    if grouped.empty:
        return None, None
    label = grouped.idxmax()
    value = grouped.max()
    return label, value


def build_insights(df: pd.DataFrame) -> dict:
    """Compute all dynamic business insights from the (already filtered) data.

    Every value is calculated live from `df` -- nothing here is hard-coded.
    """
    insights = {}

    insights["top_coal_sales"] = safe_top(df, "Coal_Type", "Total_Sales")
    insights["top_coal_profit"] = safe_top(df, "Coal_Type", "Gross_Profit")
    insights["top_state_sales"] = safe_top(df, "Customer_State", "Total_Sales")
    insights["top_customer"] = safe_top(df, "Customer_Name", "Total_Sales")
    insights["top_supplier_cost"] = safe_top(df, "Supplier_Name", "Total_Purchase_Cost")
    insights["top_transporter_cost"] = safe_top(df, "Transporter_Name", "Transport_Cost")
    insights["top_outstanding_payment_status"] = safe_top(df, "Payment_Status", "Outstanding_Amount")

    if "Invoice_Month_Label" in df.columns and not df.empty:
        monthly = (
            df.groupby(["Invoice_Month", "Invoice_Month_Label"], dropna=True)
            .agg(sales=("Total_Sales", "sum"), profit=("Gross_Profit", "sum"))
            .reset_index()
        )
        if not monthly.empty:
            best_sales = monthly.loc[monthly["sales"].idxmax()]
            best_profit = monthly.loc[monthly["profit"].idxmax()]
            insights["top_sales_month"] = (best_sales["Invoice_Month_Label"], best_sales["sales"])
            insights["top_profit_month"] = (best_profit["Invoice_Month_Label"], best_profit["profit"])
        else:
            insights["top_sales_month"] = (None, None)
            insights["top_profit_month"] = (None, None)
    else:
        insights["top_sales_month"] = (None, None)
        insights["top_profit_month"] = (None, None)

    insights["total_outstanding"] = (
        df["Outstanding_Amount"].sum() if "Outstanding_Amount" in df.columns and not df.empty else 0
    )

    return insights
