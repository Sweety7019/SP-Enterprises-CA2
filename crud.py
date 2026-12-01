"""All write operations (Create / Update / Delete). Every statement is parameterised and every
function returns (ok: bool, message: str). Successful writes run in ONE transaction and then clear
the cached data so every page shows the change immediately."""
import re

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

import db
from validators import (CUSTOMER_TYPES, STATES, compute_financials, validate_fields, validate_payment, validate_sale)

# ---- Master-table definitions: (column, label, kind, option, required) --------------------------
ENTITIES = {
    "customers": dict(table="customers", pk="customer_id", prefix="CUST", width=3, label="Customer", name_col="customer_name",
                      fields=[("customer_name", "Customer Name", "text", 100, True),
                              ("customer_type", "Customer Type", "select", CUSTOMER_TYPES, True),
                              ("city", "City", "text", 50, True), ("state", "State", "select", STATES, True)],
                      dependents=[("sales", "customer_id")]),
    "suppliers": dict(table="suppliers", pk="supplier_id", prefix="SUP", width=3, label="Supplier", name_col="supplier_name",
                      fields=[("supplier_name", "Supplier Name", "text", 100, True),
                              ("source_location", "Source Location", "text", 50, True)],
                      dependents=[("sales", "supplier_id")]),
    "transporters": dict(table="transporters", pk="transporter_id", prefix="TRN", width=3, label="Transporter", name_col="transporter_name",
                         fields=[("transporter_name", "Transporter Name", "text", 100, True)],
                         dependents=[("sales", "transporter_id")]),
    "coal_products": dict(table="coal_products", pk="coal_id", prefix=None, width=0, label="Coal Product", name_col="coal_type",
                          fields=[("coal_type", "Coal Type", "text", 50, True), ("coal_grade", "Coal Grade (e.g. G7)", "text", 10, True),
                                  ("gcv", "GCV (kcal/kg)", "int", (1000, 8000), True),
                                  ("ash_percent", "Ash %", "float", (0.0, 100.0), True),
                                  ("moisture_percent", "Moisture %", "float", (0.0, 100.0), True),
                                  ("sulphur_percent", "Sulphur %", "float", (0.0, 10.0), True)],
                          dependents=[("sales", "coal_id")]),
}


def friendly_error(exc) -> str:
    msg = str(getattr(exc, "orig", exc))
    if "Duplicate entry" in msg:
        m = re.search(r"Duplicate entry '(.*?)'", msg)
        return f"A record with the same value already exists ({m.group(1) if m else 'duplicate'})."
    if "a foreign key constraint fails" in msg:
        return ("This record is linked to other records (or the selected parent record does not exist), "
                "so the change was blocked to keep the database consistent.")
    if "Check constraint" in msg:
        return "The values violate a database rule (for example a negative amount or an invalid status)."
    return f"Database error: {msg}"


def _run(statements, success_msg):
    try:
        with db.get_engine().begin() as conn:       # all-or-nothing
            for sql, params in statements:
                conn.execute(text(sql), params)
    except IntegrityError as exc:
        return False, friendly_error(exc)
    except SQLAlchemyError as exc:
        return False, friendly_error(exc)
    db.clear_cache()
    return True, success_msg


def next_id(table, pk, prefix, width):
    ids = db.fetch_df(f"SELECT {pk} FROM {table}")[pk].astype(str)
    nums = [int(re.sub(r"\D", "", i) or 0) for i in ids if i.startswith(prefix)]
    return f"{prefix}{(max(nums) if nums else 0) + 1:0{width}d}"


# ---- Generic master CRUD ---------------------------------------------------------------------------
def _clean_values(ent, values):
    out = {}
    for col, _label, kind, _opt, _req in ent["fields"]:
        v = values.get(col)
        out[col] = v.strip() if kind == "text" and isinstance(v, str) else v
    return out


def create_row(key, values):
    ent = ENTITIES[key]
    errs = validate_fields(ent["fields"], values)
    if errs:
        return False, " ".join(errs)
    vals = _clean_values(ent, values)
    cols = [f[0] for f in ent["fields"]]
    if ent["prefix"]:
        vals[ent["pk"]] = next_id(ent["table"], ent["pk"], ent["prefix"], ent["width"])
        cols = [ent["pk"]] + cols
    sql = f"INSERT INTO {ent['table']} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"
    ok, msg = _run([(sql, vals)], f"{ent['label']} added.")
    return (ok, f"{ent['label']} {vals.get(ent['pk'], '')} added successfully.".replace("  ", " ")) if ok else (ok, msg)


def update_row(key, pk_value, values):
    ent = ENTITIES[key]
    errs = validate_fields(ent["fields"], values)
    if errs:
        return False, " ".join(errs)
    vals = _clean_values(ent, values)
    vals["_pk"] = pk_value
    sets = ", ".join(f"{f[0]} = :{f[0]}" for f in ent["fields"])
    return _run([(f"UPDATE {ent['table']} SET {sets} WHERE {ent['pk']} = :_pk", vals)], f"{ent['label']} updated.")


def dependent_count(key, pk_value) -> int:
    ent = ENTITIES[key]
    return sum(int(db.fetch_df(f"SELECT COUNT(*) n FROM {t} WHERE {c} = :v", {"v": pk_value}).iloc[0, 0])
               for t, c in ent["dependents"])


def delete_row(key, pk_value):
    """Safe delete: refuses when other records still reference this one."""
    ent = ENTITIES[key]
    n = dependent_count(key, pk_value)
    if n:
        return False, f"Cannot delete: {n} sales record(s) still reference this {ent['label'].lower()}."
    return _run([(f"DELETE FROM {ent['table']} WHERE {ent['pk']} = :v", {"v": pk_value})], f"{ent['label']} deleted.")


# ---- Sales (+ its payment record) -----------------------------------------------------------------
def get_sale(tid) -> dict | None:
    df = db.fetch_df("SELECT s.*, p.payment_terms, p.amount_paid, p.payment_status, p.payment_date "
                     "FROM sales s JOIN payments p ON p.transaction_id = s.transaction_id WHERE s.transaction_id = :t", {"t": tid})
    if df.empty:
        return None
    row = {}
    for k, v in df.iloc[0].to_dict().items():
        v = None if v is None or v != v else v
        row[k] = v.date() if hasattr(v, "date") and callable(v.date) else v      # Timestamp -> date
    return row


def suggest_invoice_no(invoice_date, tid) -> str:
    return f"INV-{invoice_date.year}-{re.sub(chr(92) + 'D', '', tid)}"      # same pattern as CA 1 data


def _sale_params(d, fin):
    return {**d, **fin, "vehicle_no": d["vehicle_no"].strip().upper()}


def create_sale(d):
    errs = validate_sale(d)
    if errs:
        return False, " ".join(errs)
    tid = next_id("sales", "transaction_id", "SE", 5)
    d = {**d, "transaction_id": tid, "invoice_no": (d.get("invoice_no") or "").strip() or suggest_invoice_no(d["invoice_date"], tid)}
    fin = compute_financials(d["quantity_tonnes"], d["purchase_rate_per_tonne"], d["selling_rate_per_tonne"],
                             d["transport_cost"], d["amount_paid"])
    p = _sale_params(d, fin)
    s1 = ("INSERT INTO sales (transaction_id, invoice_no, invoice_date, customer_id, supplier_id, coal_id, transporter_id, vehicle_no, "
          "quantity_tonnes, purchase_rate_per_tonne, selling_rate_per_tonne, total_purchase_cost, total_sales, distance_km, transport_cost, "
          "dispatch_date, delivery_date, order_status, gross_profit, profit_margin_percent) VALUES (:transaction_id, :invoice_no, :invoice_date, "
          ":customer_id, :supplier_id, :coal_id, :transporter_id, :vehicle_no, :quantity_tonnes, :purchase_rate_per_tonne, :selling_rate_per_tonne, "
          ":total_purchase_cost, :total_sales, :distance_km, :transport_cost, :dispatch_date, :delivery_date, :order_status, :gross_profit, "
          ":profit_margin_percent)")
    s2 = ("INSERT INTO payments (transaction_id, payment_terms, amount_paid, outstanding_amount, payment_status, payment_date) "
          "VALUES (:transaction_id, :payment_terms, :amount_paid, :outstanding_amount, :payment_status, :payment_date)")
    return _run([(s1, p), (s2, p)], f"Sale {tid} ({p['invoice_no']}) created.")


def update_sale(tid, d):
    errs = validate_sale(d)
    if errs:
        return False, " ".join(errs)
    fin = compute_financials(d["quantity_tonnes"], d["purchase_rate_per_tonne"], d["selling_rate_per_tonne"],
                             d["transport_cost"], d["amount_paid"])
    p = {**_sale_params(d, fin), "tid": tid, "invoice_no": d["invoice_no"].strip()}
    s1 = ("UPDATE sales SET invoice_no=:invoice_no, invoice_date=:invoice_date, customer_id=:customer_id, supplier_id=:supplier_id, coal_id=:coal_id, "
          "transporter_id=:transporter_id, vehicle_no=:vehicle_no, quantity_tonnes=:quantity_tonnes, purchase_rate_per_tonne=:purchase_rate_per_tonne, "
          "selling_rate_per_tonne=:selling_rate_per_tonne, total_purchase_cost=:total_purchase_cost, total_sales=:total_sales, distance_km=:distance_km, "
          "transport_cost=:transport_cost, dispatch_date=:dispatch_date, delivery_date=:delivery_date, order_status=:order_status, "
          "gross_profit=:gross_profit, profit_margin_percent=:profit_margin_percent WHERE transaction_id=:tid")
    s2 = ("UPDATE payments SET payment_terms=:payment_terms, amount_paid=:amount_paid, outstanding_amount=:outstanding_amount, "
          "payment_status=:payment_status, payment_date=:payment_date WHERE transaction_id=:tid")
    return _run([(s1, p), (s2, p)], f"Sale {tid} updated.")


def delete_sale(tid):
    """Deletes the sale and its payment record together (one transaction)."""
    return _run([("DELETE FROM payments WHERE transaction_id = :t", {"t": tid}),
                 ("DELETE FROM sales WHERE transaction_id = :t", {"t": tid})], f"Sale {tid} and its payment record deleted.")


def update_payment(tid, terms, amount_paid, status, payment_date):
    sale = get_sale(tid)
    if not sale:
        return False, "Sale not found."
    errs = validate_payment(sale["total_sales"], amount_paid, status, payment_date, sale["invoice_date"], sale["order_status"], terms)
    if errs:
        return False, " ".join(errs)
    outstanding = compute_financials(1, 1, float(sale["total_sales"]), 0, amount_paid)["outstanding_amount"]
    return _run([("UPDATE payments SET payment_terms=:terms, amount_paid=:paid, outstanding_amount=:out, payment_status=:st, payment_date=:dt "
                  "WHERE transaction_id=:t", {"terms": terms, "paid": amount_paid, "out": outstanding, "st": status, "dt": payment_date, "t": tid})],
                f"Payment for {tid} updated.")


def update_trip(tid, vehicle_no, distance_km, transport_cost, transporter_id):
    """Edit transport details; gross profit and margin are recalculated in the same statement."""
    from validators import VEHICLE_RE
    if not VEHICLE_RE.match((vehicle_no or "").strip().upper()):
        return False, "Vehicle number must look like JH12AB3646."
    if distance_km < 0 or transport_cost < 0:
        return False, "Distance and transport cost cannot be negative."
    return _run([("UPDATE sales SET vehicle_no=:v, distance_km=:d, transport_cost=:c, transporter_id=:tr, "
                  "gross_profit = total_sales - total_purchase_cost - :c, "
                  "profit_margin_percent = ROUND((total_sales - total_purchase_cost - :c) / total_sales * 100, 2) "
                  "WHERE transaction_id=:t", {"v": vehicle_no.strip().upper(), "d": distance_km, "c": transport_cost, "tr": transporter_id, "t": tid})],
                f"Trip details for {tid} updated; gross profit recalculated.")
