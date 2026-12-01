"""
SP Enterprises — Business Analytics Dashboard
================================================
Academic Advanced Business Analytics project.

Reads from the MySQL table `sales_clean` (database: sp_enterprises) and
renders an interactive, filterable business-intelligence style dashboard
covering sales, profitability, coal quality, geography, customers,
suppliers, logistics and payments.

CA 2: this is the Management Dashboard page, launched from app.py (streamlit run app.py).
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from db import load_data
from utils import build_insights, format_inr, format_number

# -----------------------------------------------------------------------
# PAGE CONFIG
# -----------------------------------------------------------------------
# (page config is set once in app.py)

PLOTLY_CONFIG = {"displaylogo": False}

BLUE = "#2563EB"
GREEN = "#059669"
AMBER = "#F59E0B"
PURPLE = "#7C3AED"
RED = "#DC2626"

# -----------------------------------------------------------------------
# STYLING
# -----------------------------------------------------------------------
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1300px; }

    .dash-title { font-size: 2.05rem; font-weight: 800; color: #101828; margin-bottom: 2px; }
    .dash-subtitle { font-size: 1.05rem; font-weight: 600; color: #344054; margin-bottom: 4px; }
    .dash-desc { font-size: 0.9rem; color: #667085; margin-bottom: 1.4rem; }

    .section-title { font-size: 1.2rem; font-weight: 700; color: #101828;
                      margin-top: 1.8rem; margin-bottom: 2px;
                      border-left: 4px solid #2563EB; padding-left: 10px; }
    .section-subtitle { font-size: 0.85rem; color: #667085;
                         margin-bottom: 0.9rem; padding-left: 14px; }

    .kpi-row { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 1.6rem; }
    .kpi-card { background: #ffffff; border: 1px solid #E6E8EB; border-radius: 14px;
                padding: 16px 18px; flex: 1 1 165px; min-width: 155px;
                box-shadow: 0 1px 3px rgba(16,24,40,0.05); }
    .kpi-label { font-size: 0.72rem; color: #667085; font-weight: 700;
                 text-transform: uppercase; letter-spacing: .04em; margin-bottom: 8px; }
    .kpi-value { font-size: 1.4rem; font-weight: 700; color: #101828; }

    .insight-card { background: #ffffff; border: 1px solid #E6E8EB; border-left: 4px solid #2563EB;
                     border-radius: 12px; padding: 14px 16px; flex: 1 1 220px; min-width: 220px;
                     box-shadow: 0 1px 3px rgba(16,24,40,0.05); }
    .insight-title { font-size: 0.74rem; color: #667085; font-weight: 700; margin-bottom: 6px; }
    .insight-value { font-size: 1.0rem; font-weight: 700; color: #101828; }

    .footer-note { font-size: 0.78rem; color: #98A2B3; margin-top: 2.2rem; text-align: center; }
    </style>
    """,
    unsafe_allow_html=True,
)


def kpi_card(label: str, value: str) -> str:
    return f"<div class='kpi-card'><div class='kpi-label'>{label}</div><div class='kpi-value'>{value}</div></div>"


def insight_card(title: str, value: str) -> str:
    return f"<div class='insight-card'><div class='insight-title'>{title}</div><div class='insight-value'>{value}</div></div>"


def section_header(title: str, subtitle: str) -> str:
    return f"<div class='section-title'>{title}</div><div class='section-subtitle'>{subtitle}</div>"


# -----------------------------------------------------------------------
# HEADER
# -----------------------------------------------------------------------
st.markdown("<div class='dash-title'>SP Enterprises — Business Analytics Dashboard</div>", unsafe_allow_html=True)
st.markdown("<div class='dash-subtitle'>Coal Sales, Profitability & Operations Analysis</div>", unsafe_allow_html=True)
st.markdown(
    "<div class='dash-desc'>Interactive analysis of sales, customers, coal quality, "
    "logistics and payment performance.</div>",
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------
# LOAD DATA
# -----------------------------------------------------------------------
try:
    df_full = load_data()
except Exception as exc:  # pragma: no cover - surfaced to the user, not swallowed
    st.error(
        "Could not connect to the MySQL database. Please check your "
        ".streamlit/secrets.toml configuration, that MySQL is running and that import_data.py has been run.\n\n"
        f"Technical detail: {exc}"
    )
    st.stop()

if df_full.empty:
    st.warning("The `sales_clean` table returned no rows. Please check the data in MySQL.")
    st.stop()

REQUIRED_COLUMNS = [
    "Invoice_Date", "Customer_State", "Customer_City", "Coal_Type", "Coal_Grade",
    "Customer_Type", "Payment_Status", "Order_Status", "Total_Sales", "Gross_Profit",
    "Quantity_Tonnes", "Profit_Margin_Percent", "Outstanding_Amount", "Customer_ID",
    "Transaction_ID",
]
missing = [c for c in REQUIRED_COLUMNS if c not in df_full.columns]
if missing:
    st.error(f"The following expected columns are missing from `sales_clean`: {', '.join(missing)}")
    st.stop()

# -----------------------------------------------------------------------
# SIDEBAR FILTERS
# -----------------------------------------------------------------------
FILTER_KEYS = [
    "f_date", "f_state", "f_city", "f_coal_type", "f_coal_grade",
    "f_cust_type", "f_payment_status", "f_order_status",
]


def reset_filters():
    for key in FILTER_KEYS:
        if key in st.session_state:
            del st.session_state[key]


with st.sidebar:
    st.markdown("### Filters")
    st.button("🔄 Reset Filters", on_click=reset_filters, use_container_width=True)
    if st.button("♻️ Refresh data from MySQL", use_container_width=True):
        load_data.clear()
        st.rerun()
    st.markdown("---")

    valid_dates = df_full["Invoice_Date"].dropna()
    min_date = valid_dates.min().date() if not valid_dates.empty else None
    max_date = valid_dates.max().date() if not valid_dates.empty else None

    date_range = st.date_input(
        "Invoice Date Range",
        value=st.session_state.get("f_date", (min_date, max_date)),
        min_value=min_date,
        max_value=max_date,
        key="f_date",
    )

    states = sorted(df_full["Customer_State"].dropna().unique().tolist())
    sel_states = st.multiselect(
        "Customer State", states, default=st.session_state.get("f_state", states), key="f_state"
    )

    city_pool = df_full[df_full["Customer_State"].isin(sel_states)] if sel_states else df_full
    cities = sorted(city_pool["Customer_City"].dropna().unique().tolist())
    sel_cities = st.multiselect(
        "Customer City", cities, default=st.session_state.get("f_city", cities), key="f_city"
    )

    coal_types = sorted(df_full["Coal_Type"].dropna().unique().tolist())
    sel_coal_types = st.multiselect(
        "Coal Type", coal_types, default=st.session_state.get("f_coal_type", coal_types), key="f_coal_type"
    )

    coal_grades = sorted(df_full["Coal_Grade"].dropna().unique().tolist())
    sel_coal_grades = st.multiselect(
        "Coal Grade", coal_grades, default=st.session_state.get("f_coal_grade", coal_grades), key="f_coal_grade"
    )

    cust_types = sorted(df_full["Customer_Type"].dropna().unique().tolist())
    sel_cust_types = st.multiselect(
        "Customer Type", cust_types, default=st.session_state.get("f_cust_type", cust_types), key="f_cust_type"
    )

    payment_statuses = sorted(df_full["Payment_Status"].dropna().unique().tolist())
    sel_payment_status = st.multiselect(
        "Payment Status", payment_statuses,
        default=st.session_state.get("f_payment_status", payment_statuses), key="f_payment_status",
    )

    order_statuses = sorted(df_full["Order_Status"].dropna().unique().tolist())
    sel_order_status = st.multiselect(
        "Order Status", order_statuses,
        default=st.session_state.get("f_order_status", order_statuses), key="f_order_status",
    )

# -----------------------------------------------------------------------
# APPLY FILTERS
# -----------------------------------------------------------------------
def in_filter(series: pd.Series, selected: list, all_options: list) -> pd.Series:
    """True everywhere if nothing/everything selected, else membership mask."""
    if not selected or set(selected) == set(all_options):
        return pd.Series(True, index=series.index)
    return series.isin(selected)


mask = pd.Series(True, index=df_full.index)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
    mask &= df_full["Invoice_Date"].dt.date.between(start_date, end_date)
elif isinstance(date_range, (tuple, list)) and len(date_range) == 1:
    mask &= df_full["Invoice_Date"].dt.date.eq(date_range[0])

mask &= in_filter(df_full["Customer_State"], sel_states, states)
mask &= in_filter(df_full["Customer_City"], sel_cities, cities)
mask &= in_filter(df_full["Coal_Type"], sel_coal_types, coal_types)
mask &= in_filter(df_full["Coal_Grade"], sel_coal_grades, coal_grades)
mask &= in_filter(df_full["Customer_Type"], sel_cust_types, cust_types)
mask &= in_filter(df_full["Payment_Status"], sel_payment_status, payment_statuses)
mask &= in_filter(df_full["Order_Status"], sel_order_status, order_statuses)

df = df_full[mask].copy()

with st.sidebar:
    st.markdown("---")
    st.caption(f"Showing **{len(df):,}** of **{len(df_full):,}** transactions")
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇ Download Filtered Data (CSV)",
        data=csv_bytes,
        file_name="sp_enterprises_filtered.csv",
        mime="text/csv",
        use_container_width=True,
        disabled=df.empty,
    )

if df.empty:
    st.info("No data available for the selected filters. Try adjusting or resetting the filters.")
    st.stop()

# -----------------------------------------------------------------------
# KPI SECTION
# -----------------------------------------------------------------------
total_sales = df["Total_Sales"].sum()
total_profit = df["Gross_Profit"].sum()
total_qty = df["Quantity_Tonnes"].sum()
avg_margin = df["Profit_Margin_Percent"].mean()
total_outstanding = df["Outstanding_Amount"].sum()
total_customers = df["Customer_ID"].nunique()
total_transactions = df["Transaction_ID"].count()

kpi_html = "<div class='kpi-row'>" + "".join(
    [
        kpi_card("Total Sales", format_inr(total_sales)),
        kpi_card("Total Gross Profit", format_inr(total_profit)),
        kpi_card("Total Quantity Sold", f"{format_number(total_qty)} T"),
        kpi_card("Avg Profit Margin", f"{avg_margin:.1f}%" if pd.notna(avg_margin) else "0%"),
        kpi_card("Total Outstanding", format_inr(total_outstanding)),
        kpi_card("Total Customers", format_number(total_customers)),
        kpi_card("Total Transactions", format_number(total_transactions)),
    ]
) + "</div>"
st.markdown(kpi_html, unsafe_allow_html=True)

# -----------------------------------------------------------------------
# SECTION 1 — SALES OVERVIEW
# -----------------------------------------------------------------------
st.markdown(section_header("Sales Overview", "Monthly trend of revenue and profitability"), unsafe_allow_html=True)

monthly = (
    df.groupby(["Invoice_Month", "Invoice_Month_Label"], dropna=True)
    .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"))
    .reset_index()
    .sort_values("Invoice_Month")
)

fig1 = make_subplots(specs=[[{"secondary_y": True}]])
fig1.add_trace(
    go.Scatter(
        x=monthly["Invoice_Month_Label"], y=monthly["Total_Sales"],
        name="Total Sales", mode="lines+markers", line=dict(color=BLUE, width=3),
    ),
    secondary_y=False,
)
fig1.add_trace(
    go.Scatter(
        x=monthly["Invoice_Month_Label"], y=monthly["Gross_Profit"],
        name="Gross Profit", mode="lines+markers", line=dict(color=GREEN, width=3, dash="dot"),
    ),
    secondary_y=True,
)
fig1.update_layout(
    title="Monthly Sales & Profit Trend",
    template="plotly_white",
    hovermode="x unified",
    legend=dict(orientation="h", y=1.15),
    height=420,
    margin=dict(t=70, b=40, l=10, r=10),
)
fig1.update_yaxes(title_text="Total Sales (₹)", secondary_y=False)
fig1.update_yaxes(title_text="Gross Profit (₹)", secondary_y=True)
st.plotly_chart(fig1, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 2 — PRODUCT / COAL ANALYSIS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Product / Coal Analysis", "Performance and quality profile of each coal type and grade"),
    unsafe_allow_html=True,
)

col1, col2 = st.columns(2)

with col1:
    coal_type_agg = (
        df.groupby("Coal_Type", dropna=True)
        .agg(Total_Sales=("Total_Sales", "sum"), Quantity_Tonnes=("Quantity_Tonnes", "sum"),
             Gross_Profit=("Gross_Profit", "sum"))
        .reset_index()
        .sort_values("Total_Sales")
    )
    fig3 = px.bar(
        coal_type_agg, x="Total_Sales", y="Coal_Type", orientation="h",
        template="plotly_white", title="Sales by Coal Type",
        color_discrete_sequence=[BLUE],
        hover_data={"Quantity_Tonnes": ":,.0f", "Gross_Profit": ":,.0f", "Total_Sales": ":,.0f"},
    )
    fig3.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                        xaxis_title="Total Sales (₹)", yaxis_title="")
    st.plotly_chart(fig3, use_container_width=True, config=PLOTLY_CONFIG)

with col2:
    coal_grade_agg = (
        df.groupby("Coal_Grade", dropna=True)
        .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"))
        .reset_index()
    )
    melted4 = coal_grade_agg.melt(id_vars="Coal_Grade", value_vars=["Total_Sales", "Gross_Profit"],
                                   var_name="Metric", value_name="Value")
    fig4 = px.bar(
        melted4, x="Coal_Grade", y="Value", color="Metric", barmode="group",
        template="plotly_white", title="Sales & Profit by Coal Grade",
        color_discrete_map={"Total_Sales": BLUE, "Gross_Profit": GREEN},
    )
    fig4.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                        yaxis_title="Amount (₹)", xaxis_title="Coal Grade")
    st.plotly_chart(fig4, use_container_width=True, config=PLOTLY_CONFIG)

QUALITY_METRICS = {
    "GCV": "GCV (kcal/kg)",
    "Ash_Percent": "Ash %",
    "Moisture_Percent": "Moisture %",
    "Sulphur_Percent": "Sulphur %",
}
available_quality_metrics = {k: v for k, v in QUALITY_METRICS.items() if k in df.columns}

if available_quality_metrics:
    quality_metric = st.selectbox(
        "Coal Quality Analysis — select a metric to compare across coal types",
        options=list(available_quality_metrics.keys()),
        format_func=lambda k: available_quality_metrics[k],
    )
    quality_agg = (
        df.groupby("Coal_Type", dropna=True)[quality_metric]
        .mean()
        .reset_index()
        .sort_values(quality_metric, ascending=False)
    )
    fig5 = px.bar(
        quality_agg, x="Coal_Type", y=quality_metric, template="plotly_white",
        title=f"Average {available_quality_metrics[quality_metric]} by Coal Type",
        color_discrete_sequence=[PURPLE],
    )
    fig5.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                        yaxis_title=available_quality_metrics[quality_metric], xaxis_title="Coal Type")
    st.plotly_chart(fig5, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 3 — GEOGRAPHICAL ANALYSIS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Geographical Analysis", "Regional performance across Bihar, Jharkhand and key cities"),
    unsafe_allow_html=True,
)

state_agg = (
    df.groupby("Customer_State", dropna=True)
    .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"),
         Quantity_Tonnes=("Quantity_Tonnes", "sum"), Transactions=("Transaction_ID", "nunique"))
    .reset_index()
)

metrics_map = [
    ("Total_Sales", "Sales (₹)", BLUE), ("Gross_Profit", "Profit (₹)", GREEN),
    ("Quantity_Tonnes", "Quantity (T)", AMBER), ("Transactions", "Transactions", PURPLE),
]
fig6 = make_subplots(rows=1, cols=4, subplot_titles=[m[1] for m in metrics_map])
for i, (col, _label, color) in enumerate(metrics_map, start=1):
    fig6.add_trace(
        go.Bar(x=state_agg["Customer_State"], y=state_agg[col], marker_color=color, showlegend=False),
        row=1, col=i,
    )
fig6.update_layout(
    template="plotly_white", height=360, margin=dict(t=70, b=20, l=10, r=10),
    title="Bihar vs Jharkhand — Performance Comparison",
)
st.plotly_chart(fig6, use_container_width=True, config=PLOTLY_CONFIG)

city_agg = (
    df.groupby("Customer_City", dropna=True)
    .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"))
    .reset_index()
    .sort_values("Total_Sales", ascending=False)
    .head(10)
    .sort_values("Total_Sales")
)
fig7 = px.bar(
    city_agg, x="Total_Sales", y="Customer_City", orientation="h", template="plotly_white",
    title="Top 10 Cities by Sales", color_discrete_sequence=[BLUE],
    hover_data={"Gross_Profit": ":,.0f", "Total_Sales": ":,.0f"},
)
fig7.update_layout(height=420, margin=dict(t=50, b=20, l=10, r=10),
                    xaxis_title="Total Sales (₹)", yaxis_title="")
st.plotly_chart(fig7, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 4 — CUSTOMER ANALYSIS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Customer Analysis", "Who is driving revenue, and how different customer segments compare"),
    unsafe_allow_html=True,
)

cust_agg = (
    df.groupby("Customer_Name", dropna=True)
    .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"),
         Transactions=("Transaction_ID", "nunique"))
    .reset_index()
    .sort_values("Total_Sales", ascending=False)
    .head(10)
    .sort_values("Total_Sales")
)
fig8 = px.bar(
    cust_agg, x="Total_Sales", y="Customer_Name", orientation="h", template="plotly_white",
    title="Top 10 Customers by Sales", color_discrete_sequence=[GREEN],
    hover_data={"Gross_Profit": ":,.0f", "Transactions": True, "Total_Sales": ":,.0f"},
)
fig8.update_layout(height=420, margin=dict(t=50, b=20, l=10, r=10),
                    xaxis_title="Total Sales (₹)", yaxis_title="")
st.plotly_chart(fig8, use_container_width=True, config=PLOTLY_CONFIG)

ctype_agg = (
    df.groupby("Customer_Type", dropna=True)
    .agg(Total_Sales=("Total_Sales", "sum"), Gross_Profit=("Gross_Profit", "sum"))
    .reset_index()
)
melted9 = ctype_agg.melt(id_vars="Customer_Type", value_vars=["Total_Sales", "Gross_Profit"],
                          var_name="Metric", value_name="Value")
fig9 = px.bar(
    melted9, x="Customer_Type", y="Value", color="Metric", barmode="group", template="plotly_white",
    title="Sales & Profit by Customer Type",
    color_discrete_map={"Total_Sales": BLUE, "Gross_Profit": GREEN},
)
fig9.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                    yaxis_title="Amount (₹)", xaxis_title="Customer Type")
st.plotly_chart(fig9, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 5 — SUPPLIER & LOGISTICS ANALYSIS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Supplier & Logistics Analysis", "Procurement cost and transportation efficiency"),
    unsafe_allow_html=True,
)

supplier_agg = (
    df.groupby("Supplier_Name", dropna=True)
    .agg(Total_Purchase_Cost=("Total_Purchase_Cost", "sum"), Quantity_Tonnes=("Quantity_Tonnes", "sum"))
    .reset_index()
    .sort_values("Total_Purchase_Cost", ascending=False)
    .head(10)
    .sort_values("Total_Purchase_Cost")
)
fig10 = px.bar(
    supplier_agg, x="Total_Purchase_Cost", y="Supplier_Name", orientation="h", template="plotly_white",
    title="Top Suppliers by Purchase Cost", color_discrete_sequence=[AMBER],
    hover_data={"Quantity_Tonnes": ":,.0f", "Total_Purchase_Cost": ":,.0f"},
)
fig10.update_layout(height=400, margin=dict(t=50, b=20, l=10, r=10),
                     xaxis_title="Purchase Cost (₹)", yaxis_title="")
st.plotly_chart(fig10, use_container_width=True, config=PLOTLY_CONFIG)

transporter_agg = (
    df.groupby("Transporter_Name", dropna=True)
    .agg(Deliveries=("Transaction_ID", "nunique"), Transport_Cost=("Transport_Cost", "sum"),
         Avg_Distance_KM=("Distance_KM", "mean"))
    .reset_index()
    .sort_values("Transport_Cost", ascending=False)
    .head(10)
)

st.markdown("**Transporter Performance (Top 10 by transport cost)**")
display_transporter = transporter_agg.rename(columns={"Transporter_Name": "Transporter"}).copy()
display_transporter["Transport_Cost"] = display_transporter["Transport_Cost"].apply(format_inr)
display_transporter["Avg_Distance_KM"] = display_transporter["Avg_Distance_KM"].apply(
    lambda v: f"{v:.0f} km" if pd.notna(v) else "-"
)
display_transporter["Deliveries"] = display_transporter["Deliveries"].apply(format_number)
st.dataframe(display_transporter, use_container_width=True, hide_index=True)

fig11 = px.bar(
    transporter_agg.sort_values("Transport_Cost"), x="Transport_Cost", y="Transporter_Name",
    orientation="h", template="plotly_white", title="Transport Cost by Transporter (Top 10)",
    color_discrete_sequence=[PURPLE],
)
fig11.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                     xaxis_title="Transport Cost (₹)", yaxis_title="")
st.plotly_chart(fig11, use_container_width=True, config=PLOTLY_CONFIG)

source_agg = (
    df.groupby("Source_Location", dropna=True)
    .agg(Transport_Cost=("Transport_Cost", "sum"), Avg_Distance_KM=("Distance_KM", "mean"))
    .reset_index()
    .sort_values("Transport_Cost", ascending=False)
    .head(10)
    .sort_values("Transport_Cost")
)
fig12 = px.bar(
    source_agg, x="Transport_Cost", y="Source_Location", orientation="h", template="plotly_white",
    title="Transportation Cost by Source Location", color_discrete_sequence=[RED],
    hover_data={"Avg_Distance_KM": ":.0f"},
)
fig12.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                     xaxis_title="Transport Cost (₹)", yaxis_title="")
st.plotly_chart(fig12, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 6 — PAYMENT & ORDER ANALYSIS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Payment & Order Analysis", "Collections performance and order fulfilment status"),
    unsafe_allow_html=True,
)

pay_agg = (
    df.groupby("Payment_Status", dropna=True)
    .agg(Transactions=("Transaction_ID", "nunique"), Total_Sales=("Total_Sales", "sum"),
         Amount_Paid=("Amount_Paid", "sum"), Outstanding_Amount=("Outstanding_Amount", "sum"))
    .reset_index()
)

col_a, col_b = st.columns(2)
with col_a:
    fig13a = px.pie(
        pay_agg, names="Payment_Status", values="Transactions", template="plotly_white",
        title="Transactions by Payment Status", hole=0.45,
        color_discrete_sequence=[BLUE, GREEN, AMBER, RED, PURPLE],
    )
    fig13a.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10))
    st.plotly_chart(fig13a, use_container_width=True, config=PLOTLY_CONFIG)
with col_b:
    melted13 = pay_agg.melt(
        id_vars="Payment_Status",
        value_vars=["Total_Sales", "Amount_Paid", "Outstanding_Amount"],
        var_name="Metric", value_name="Value",
    )
    fig13b = px.bar(
        melted13, x="Payment_Status", y="Value", color="Metric", barmode="group", template="plotly_white",
        title="Sales, Paid & Outstanding by Payment Status",
        color_discrete_map={"Total_Sales": BLUE, "Amount_Paid": GREEN, "Outstanding_Amount": RED},
    )
    fig13b.update_layout(height=380, margin=dict(t=50, b=20, l=10, r=10),
                          yaxis_title="Amount (₹)", xaxis_title="Payment Status")
    st.plotly_chart(fig13b, use_container_width=True, config=PLOTLY_CONFIG)

order_agg = (
    df.groupby("Order_Status", dropna=True)
    .agg(Orders=("Transaction_ID", "nunique"), Total_Sales=("Total_Sales", "sum"))
    .reset_index()
)
col_c, col_d = st.columns(2)
with col_c:
    fig14a = px.bar(
        order_agg, x="Order_Status", y="Orders", template="plotly_white",
        title="Order Count by Status", color_discrete_sequence=[BLUE],
    )
    fig14a.update_layout(height=360, margin=dict(t=50, b=20, l=10, r=10), xaxis_title="Order Status")
    st.plotly_chart(fig14a, use_container_width=True, config=PLOTLY_CONFIG)
with col_d:
    fig14b = px.bar(
        order_agg, x="Order_Status", y="Total_Sales", template="plotly_white",
        title="Sales by Order Status", color_discrete_sequence=[GREEN],
    )
    fig14b.update_layout(height=360, margin=dict(t=50, b=20, l=10, r=10),
                          xaxis_title="Order Status", yaxis_title="Total Sales (₹)")
    st.plotly_chart(fig14b, use_container_width=True, config=PLOTLY_CONFIG)

# -----------------------------------------------------------------------
# SECTION 7 — BUSINESS INSIGHTS
# -----------------------------------------------------------------------
st.markdown(
    section_header("Key Business Insights", "Automatically generated from the currently filtered data"),
    unsafe_allow_html=True,
)

insights = build_insights(df)
cards = []

label, val = insights["top_coal_sales"]
if label is not None:
    cards.append(insight_card("Highest Revenue Coal Type", f"{label} — {format_inr(val)}"))

label, val = insights["top_coal_profit"]
if label is not None:
    cards.append(insight_card("Highest Profit Coal Type", f"{label} — {format_inr(val)}"))

label, val = insights["top_state_sales"]
if label is not None:
    cards.append(insight_card("Highest Sales State", f"{label} — {format_inr(val)}"))

label, val = insights["top_customer"]
if label is not None:
    cards.append(insight_card("Top Customer", f"{label} — {format_inr(val)}"))

label, val = insights["top_sales_month"]
if label is not None:
    cards.append(insight_card("Highest Sales Month", f"{label} — {format_inr(val)}"))

label, val = insights["top_profit_month"]
if label is not None:
    cards.append(insight_card("Highest Profit Month", f"{label} — {format_inr(val)}"))

cards.append(insight_card("Total Outstanding Amount", format_inr(insights["total_outstanding"])))

if cards:
    st.markdown("<div class='kpi-row'>" + "".join(cards) + "</div>", unsafe_allow_html=True)

# --- Business interpretation (built dynamically from the insight values) ---
coal_label = insights["top_coal_sales"][0]
state_label = insights["top_state_sales"][0]
customer_label = insights["top_customer"][0]
outstanding_label, _ = insights["top_outstanding_payment_status"]
transporter_label, _ = insights["top_transporter_cost"]
supplier_label, _ = insights["top_supplier_cost"]

interpretation_lines = []
if coal_label:
    interpretation_lines.append(
        f"**{coal_label}** is the leading revenue-generating coal type for SP Enterprises in the "
        "selected period, and should be prioritised when planning procurement and inventory."
    )
if state_label:
    interpretation_lines.append(
        f"**{state_label}** contributes the largest share of sales among the operating regions, "
        "indicating where distribution and customer relationships are currently strongest."
    )
if customer_label:
    interpretation_lines.append(
        f"**{customer_label}** is the single largest contributor to revenue, making it a key "
        "account worth prioritising for retention and relationship management."
    )
if outstanding_label:
    interpretation_lines.append(
        f"The **{outstanding_label}** category accounts for the largest share of outstanding dues "
        f"(total outstanding across the filtered data: {format_inr(insights['total_outstanding'])}), "
        "which may need closer follow-up to protect cash flow."
    )
if transporter_label:
    interpretation_lines.append(
        f"**{transporter_label}** incurs the highest transportation cost, which is worth reviewing "
        "for potential route or rate optimisation."
    )
if supplier_label:
    interpretation_lines.append(
        f"**{supplier_label}** is the largest source of procurement cost, making it a key supplier "
        "relationship to monitor for pricing and reliability."
    )

st.markdown("#### Business Interpretation")
if interpretation_lines:
    st.markdown("\n\n".join(interpretation_lines))
else:
    st.markdown("Not enough data to generate an interpretation for the current filter selection.")

st.markdown(
    "<div class='footer-note'>SP Enterprises — Academic Business Analytics Project · "
    "Data source: MySQL (sales_clean)</div>",
    unsafe_allow_html=True,
)
