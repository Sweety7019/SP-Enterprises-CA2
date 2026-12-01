"""One-time (re-runnable) import of the ORIGINAL CA 1 dataset into the normalised MySQL schema.

    python import_data.py --dry-run   # clean + validate only, no database needed
    python import_data.py             # create tables (schema.sql) and import
    python import_data.py --verify    # compare MySQL totals against the CSV

Safe to re-run: rows are inserted with INSERT IGNORE on the primary keys, so nothing is duplicated
and records you edited in the app are never overwritten. The CSV and the CA 1 `sales_clean` table
are never modified.
"""
import argparse
import re
import sys

import pandas as pd

import config
from validators import clean_currency, compute_financials, parse_date

CURRENCY_COLS = ["Purchase_Rate_Per_Tonne", "Selling_Rate_Per_Tonne", "Total_Purchase_Cost", "Total_Sales",
                 "Transport_Cost", "Gross_Profit", "Amount_Paid", "Outstanding_Amount"]
NUMBER_COLS = ["GCV", "Ash_Percent", "Moisture_Percent", "Sulphur_Percent", "Quantity_Tonnes", "Distance_KM",
               "Profit_Margin_Percent"]
DATE_COLS = ["Invoice_Date", "Dispatch_Date", "Delivery_Date", "Payment_Date"]


def load_and_clean(path=config.DATA_CSV) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    df = df.apply(lambda s: s.str.strip())
    for c in CURRENCY_COLS:           # '?3,39,900' (rupee symbol + Indian digit grouping) -> number
        df[c] = df[c].map(clean_currency)
    for c in NUMBER_COLS:
        df[c] = pd.to_numeric(df[c], errors="raise")
    for c in DATE_COLS:               # dd-mm-yyyy -> date; blanks stay None (NOT filled)
        df[c] = df[c].map(parse_date)
    return df


def quality_report(df: pd.DataFrame) -> bool:
    print(f"Rows: {len(df)}   Columns: {df.shape[1]}")
    miss = {c: int(df[c].isna().sum()) for c in df.columns if df[c].isna().sum() or (df[c] == "").sum()}
    print("Missing values:", miss or "none")
    canc = df["Order_Status"].eq("Cancelled")
    print(f"  Delivery_Date missing for {int(df.Delivery_Date.isna().sum())} rows; "
          f"all Cancelled? {bool(df.Delivery_Date.isna().sum() == canc.sum() and df[canc].Delivery_Date.isna().all())}")
    nopay = df["Payment_Status"].isin(["Pending", "Overdue", "Cancelled"])
    print(f"  Payment_Date missing for {int(df.Payment_Date.isna().sum())} rows; "
          f"exactly the Pending/Overdue/Cancelled rows? {bool((df.Payment_Date.isna() == nopay).all())} -> kept as NULL")
    checks = {
        "duplicate Transaction_ID": int(df.Transaction_ID.duplicated().sum()),
        "duplicate Invoice_No": int(df.Invoice_No.duplicated().sum()),
        "Total_Sales != Qty x Selling rate": int(((df.Quantity_Tonnes * df.Selling_Rate_Per_Tonne - df.Total_Sales).abs() > .01).sum()),
        "Total_Purchase != Qty x Purchase rate": int(((df.Quantity_Tonnes * df.Purchase_Rate_Per_Tonne - df.Total_Purchase_Cost).abs() > .01).sum()),
        "Gross_Profit != Sales - Purchase - Transport": int(((df.Total_Sales - df.Total_Purchase_Cost - df.Transport_Cost - df.Gross_Profit).abs() > .01).sum()),
        "Outstanding != Sales - Paid": int(((df.Total_Sales - df.Amount_Paid - df.Outstanding_Amount).abs() > .01).sum()),
        "Dispatch before Invoice": int((pd.to_datetime(df.Dispatch_Date) < pd.to_datetime(df.Invoice_Date)).sum()),
        "Delivery before Dispatch": int((pd.to_datetime(df.Delivery_Date) < pd.to_datetime(df.Dispatch_Date)).sum()),
    }
    for key, cols in {"Customer": ["Customer_ID", "Customer_Name", "Customer_Type", "Customer_City", "Customer_State"],
                      "Supplier": ["Supplier_ID", "Supplier_Name", "Source_Location"],
                      "Transporter": ["Transporter_ID", "Transporter_Name"]}.items():
        checks[f"{key}: ID maps to >1 attribute set"] = int(df[cols].drop_duplicates().shape[0] - df[cols[0]].nunique())
    coal = ["Coal_Type", "Coal_Grade", "GCV", "Ash_Percent", "Moisture_Percent", "Sulphur_Percent"]
    checks["Coal type+grade maps to >1 quality set"] = int(df[coal].drop_duplicates().shape[0] - df[["Coal_Type", "Coal_Grade"]].drop_duplicates().shape[0])
    ok = True
    for name, n in checks.items():
        print(f"  [{'OK' if n == 0 else 'FAIL'}] {name}: {n}")
        ok &= n == 0
    print(f"Entities: {df.Customer_ID.nunique()} customers, {df.Supplier_ID.nunique()} suppliers, "
          f"{df.Transporter_ID.nunique()} transporters, {df[['Coal_Type','Coal_Grade']].drop_duplicates().shape[0]} coal products")
    print(f"Totals: sales={df.Total_Sales.sum():,.0f}  profit={df.Gross_Profit.sum():,.0f}  "
          f"qty={df.Quantity_Tonnes.sum():,.0f}  outstanding={df.Outstanding_Amount.sum():,.0f}  "
          f"transport={df.Transport_Cost.sum():,.0f}")
    return ok


def _clean_none(v):
    return None if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT else v


def _rows(frame):
    return [{k: _clean_none(v) for k, v in r.items()} for r in frame.to_dict("records")]


def run_import(df: pd.DataFrame):
    from sqlalchemy import text
    engine = config.make_engine()
    sql = "\n".join(l for l in config.SCHEMA_SQL.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("--"))
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    statements = [s for s in statements if not re.match(r"(?i)^(CREATE DATABASE|USE)\b", s)]
    count = lambda c, t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
    with engine.begin() as conn:                      # single transaction for the data load
        for s in statements:
            conn.execute(text(s))
        before = {t: count(conn, t) for t in ("customers", "suppliers", "transporters", "coal_products", "sales", "payments")}
        conn.execute(text("INSERT IGNORE INTO customers VALUES (:id,:name,:type,:city,:state)"),
                     _rows(df[["Customer_ID", "Customer_Name", "Customer_Type", "Customer_City", "Customer_State"]]
                           .drop_duplicates().set_axis(["id", "name", "type", "city", "state"], axis=1)))
        conn.execute(text("INSERT IGNORE INTO suppliers VALUES (:id,:name,:loc)"),
                     _rows(df[["Supplier_ID", "Supplier_Name", "Source_Location"]].drop_duplicates().set_axis(["id", "name", "loc"], axis=1)))
        conn.execute(text("INSERT IGNORE INTO transporters VALUES (:id,:name)"),
                     _rows(df[["Transporter_ID", "Transporter_Name"]].drop_duplicates().set_axis(["id", "name"], axis=1)))
        conn.execute(text("INSERT IGNORE INTO coal_products (coal_type,coal_grade,gcv,ash_percent,moisture_percent,sulphur_percent) "
                          "VALUES (:t,:g,:gcv,:ash,:moi,:sul)"),
                     _rows(df[["Coal_Type", "Coal_Grade", "GCV", "Ash_Percent", "Moisture_Percent", "Sulphur_Percent"]]
                           .drop_duplicates(["Coal_Type", "Coal_Grade"]).set_axis(["t", "g", "gcv", "ash", "moi", "sul"], axis=1)))
        coal_map = {(r[0], r[1]): r[2] for r in conn.execute(text("SELECT coal_type, coal_grade, coal_id FROM coal_products"))}
        df = df.assign(coal_id=[coal_map[(t, g)] for t, g in zip(df.Coal_Type, df.Coal_Grade)])
        sales = df[["Transaction_ID", "Invoice_No", "Invoice_Date", "Customer_ID", "Supplier_ID", "coal_id", "Transporter_ID",
                    "Vehicle_No", "Quantity_Tonnes", "Purchase_Rate_Per_Tonne", "Selling_Rate_Per_Tonne", "Total_Purchase_Cost",
                    "Total_Sales", "Distance_KM", "Transport_Cost", "Dispatch_Date", "Delivery_Date", "Order_Status",
                    "Gross_Profit", "Profit_Margin_Percent"]]
        conn.execute(text("INSERT IGNORE INTO sales VALUES (" + ",".join(f":{c}" for c in sales.columns) + ")"), _rows(sales))
        pay = df[["Transaction_ID", "Payment_Terms", "Amount_Paid", "Outstanding_Amount", "Payment_Status", "Payment_Date"]]
        conn.execute(text("INSERT IGNORE INTO payments VALUES (" + ",".join(f":{c}" for c in pay.columns) + ")"), _rows(pay))
        after = {t: count(conn, t) for t in before}
    for t in before:
        print(f"  {t:14s} before={before[t]:5d}  after={after[t]:5d}  inserted={after[t]-before[t]}")


def verify(df: pd.DataFrame):
    from sqlalchemy import text
    with config.make_engine().connect() as conn:
        row = conn.execute(text("SELECT COUNT(*), SUM(Total_Sales), SUM(Gross_Profit), SUM(Quantity_Tonnes), "
                                "SUM(Outstanding_Amount), COUNT(DISTINCT Customer_ID) FROM v_sales_clean")).one()
    csv = (len(df), df.Total_Sales.sum(), df.Gross_Profit.sum(), df.Quantity_Tonnes.sum(), df.Outstanding_Amount.sum(), df.Customer_ID.nunique())
    for name, a, b in zip(["transactions", "total sales", "gross profit", "quantity", "outstanding", "customers"], row, csv):
        print(f"  {name:14s} MySQL={float(a):>16,.2f}  CSV={float(b):>16,.2f}  {'MATCH' if abs(float(a)-float(b)) < .01 else 'DIFFERENT (expected if you have edited data in the app)'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="clean and validate only")
    ap.add_argument("--verify", action="store_true", help="compare MySQL with the CSV")
    args = ap.parse_args()
    data = load_and_clean()
    print("== Data quality report ==")
    good = quality_report(data)
    if args.dry_run:
        sys.exit(0 if good else 1)
    if not good:
        sys.exit("Validation failed - import aborted.")
    if args.verify:
        verify(data)
    else:
        print("== Importing ==")
        run_import(data)
        print("== Verification ==")
        verify(data)
