"""Pure helper functions (no database / Streamlit): cleaning, financial maths and validation."""
import math
import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

CUSTOMER_TYPES = ["Brick Kiln", "Cement Unit", "Dealer", "Industrial Buyer", "Small Industry", "Trader"]
STATES = ["Bihar", "Jharkhand"]
ORDER_STATUSES = ["Delivered", "Pending", "Cancelled"]
PAYMENT_STATUSES = ["Paid", "Partially Paid", "Pending", "Overdue", "Cancelled"]
PAYMENT_TERMS = ["15 Days", "30 Days", "45 Days"]
VEHICLE_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{4}$")
_NULLS = {"", "nan", "none", "null", "nat"}


def clean_currency(value):
    """'?3,39,900' / '₹3,39,900' / 'Rs. 3,39,900' -> 339900.0 ; blank -> None."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    s = str(value).strip()
    if s.lower() in _NULLS:
        return None
    s = re.sub(r"[^\d.\-]", "", s)
    if s in ("", "-", "."):
        return None
    return float(s)


def parse_date(value):
    """'24-12-2024' (or ISO '2024-12-24') -> date ; blank -> None (never filled)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if s.lower() in _NULLS:
        return None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date: {value!r}")


def _d(x) -> Decimal:
    return Decimal(str(x))


def _q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute_financials(qty, purchase_rate, selling_rate, transport_cost, amount_paid) -> dict:
    """Same formulas that hold for all 1,200 CA 1 rows (verified): GP = Sales - Purchase - Transport."""
    q, pr, sr, tc, ap = _d(qty), _d(purchase_rate), _d(selling_rate), _d(transport_cost), _d(amount_paid)
    total_purchase = _q(q * pr)
    total_sales = _q(q * sr)
    gross_profit = _q(total_sales - total_purchase - tc)
    margin = _q(gross_profit / total_sales * 100) if total_sales else Decimal("0.00")
    return {"total_purchase_cost": total_purchase, "total_sales": total_sales, "gross_profit": gross_profit,
            "profit_margin_percent": margin, "outstanding_amount": _q(total_sales - ap)}


def validate_sale(d: dict) -> list:
    """Return a list of error messages ([] = valid). Dates must be date objects or None."""
    e = []
    for key, label in [("customer_id", "Customer"), ("supplier_id", "Supplier"), ("coal_id", "Coal product"),
                       ("transporter_id", "Transporter")]:
        if not d.get(key):
            e.append(f"{label} is required.")
    veh = (d.get("vehicle_no") or "").strip().upper()
    if not VEHICLE_RE.match(veh):
        e.append("Vehicle number must look like JH12AB3646 (2 letters, 2 digits, 1-3 letters, 4 digits).")
    if not d.get("quantity_tonnes") or d["quantity_tonnes"] <= 0:
        e.append("Quantity must be greater than 0.")
    if not d.get("purchase_rate_per_tonne") or d["purchase_rate_per_tonne"] <= 0:
        e.append("Purchase rate must be greater than 0.")
    if not d.get("selling_rate_per_tonne") or d["selling_rate_per_tonne"] <= 0:
        e.append("Selling rate must be greater than 0.")
    if d.get("distance_km") is None or d["distance_km"] < 0:
        e.append("Distance cannot be negative.")
    if d.get("transport_cost") is None or d["transport_cost"] < 0:
        e.append("Transport cost cannot be negative.")
    inv, disp, deliv = d.get("invoice_date"), d.get("dispatch_date"), d.get("delivery_date")
    if not inv or not disp:
        e.append("Invoice date and dispatch date are required.")
    if inv and disp and disp < inv:
        e.append("Dispatch date cannot be before the invoice date.")
    if disp and deliv and deliv < disp:
        e.append("Delivery date cannot be before the dispatch date.")
    status = d.get("order_status")
    if status not in ORDER_STATUSES:
        e.append("Select a valid order status.")
    if status == "Cancelled" and deliv:
        e.append("A cancelled order cannot have a delivery date.")
    if status == "Delivered" and not deliv:
        e.append("A delivered order needs a delivery date.")
    if all(d.get(k) for k in ("quantity_tonnes", "purchase_rate_per_tonne", "selling_rate_per_tonne")) \
            and d.get("transport_cost") is not None:
        fin = compute_financials(d["quantity_tonnes"], d["purchase_rate_per_tonne"],
                                 d["selling_rate_per_tonne"], d["transport_cost"], d.get("amount_paid") or 0)
        e += validate_payment(fin["total_sales"], d.get("amount_paid") or 0, d.get("payment_status"),
                              d.get("payment_date"), inv, status, d.get("payment_terms"))
    return e


def validate_payment(total_sales, amount_paid, status, payment_date, invoice_date, order_status, terms) -> list:
    e = []
    paid, total = _d(amount_paid), _d(total_sales)
    if terms not in PAYMENT_TERMS:
        e.append("Select valid payment terms.")
    if status not in PAYMENT_STATUSES:
        return e + ["Select a valid payment status."]
    if paid < 0:
        e.append("Amount paid cannot be negative.")
    if paid > total:
        e.append(f"Amount paid (₹{paid:,.2f}) cannot exceed total sales (₹{total:,.2f}).")
    if status == "Paid" and paid != total:
        e.append("Status 'Paid' requires amount paid = total sales.")
    if status == "Partially Paid" and not (0 < paid < total):
        e.append("Status 'Partially Paid' requires 0 < amount paid < total sales.")
    if status in ("Pending", "Overdue", "Cancelled") and paid != 0:
        e.append(f"Status '{status}' requires amount paid = 0.")
    if status in ("Paid", "Partially Paid") and not payment_date:
        e.append("A payment date is required when money has been received.")
    if status in ("Pending", "Overdue", "Cancelled") and payment_date:
        e.append(f"Status '{status}' must not have a payment date (leave it empty).")
    if payment_date and invoice_date and payment_date < invoice_date:
        e.append("Payment date cannot be before the invoice date.")
    if (status == "Cancelled") != (order_status == "Cancelled"):
        e.append("Order status and payment status must both be 'Cancelled' together.")
    return e


def validate_fields(spec: list, values: dict) -> list:
    """Validate a master-table form. spec items: (col, label, kind, option, required)."""
    e = []
    for col, label, kind, opt, required in spec:
        v = values.get(col)
        if kind == "text":
            v = (v or "").strip()
            if required and not v:
                e.append(f"{label} is required.")
            elif len(v) > opt:
                e.append(f"{label} must be at most {opt} characters.")
        elif kind == "select" and required and not v:
            e.append(f"{label} is required.")
        elif kind in ("int", "float"):
            lo, hi = opt
            if v is None or v < lo or v > hi:
                e.append(f"{label} must be between {lo} and {hi}.")
    return e
