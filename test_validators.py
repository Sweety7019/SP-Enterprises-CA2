"""Run:  python -m pytest tests   (or: python tests/test_validators.py)"""
import sys, pathlib
from datetime import date
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from validators import clean_currency, compute_financials, parse_date, validate_sale


def test_currency():
    assert clean_currency("?3,39,900") == 339900.0 and clean_currency("₹4,254") == 4254.0 and clean_currency("") is None


def test_dates():
    assert parse_date("24-12-2024") == date(2024, 12, 24) and parse_date("") is None and parse_date("nan") is None


def test_financials_match_ca1_row():  # SE00001: 10 t, 3675 / 4254, transport 4174, paid 42540
    f = compute_financials(10, 3675, 4254, 4174, 42540)
    assert float(f["total_sales"]) == 42540 and float(f["gross_profit"]) == 1616 and float(f["profit_margin_percent"]) == 3.8 and float(f["outstanding_amount"]) == 0


def _good():
    return dict(customer_id="C", supplier_id="S", coal_id=1, transporter_id="T", vehicle_no="JH12AB3646", quantity_tonnes=10, purchase_rate_per_tonne=3675,
                selling_rate_per_tonne=4254, distance_km=131, transport_cost=4174, invoice_date=date(2024, 12, 24), dispatch_date=date(2024, 12, 26),
                delivery_date=date(2024, 12, 29), order_status="Delivered", payment_terms="15 Days", amount_paid=42540, payment_status="Paid",
                payment_date=date(2025, 1, 6))


def test_valid_and_invalid_sales():
    assert validate_sale(_good()) == []
    assert len(validate_sale({**_good(), "quantity_tonnes": 0, "delivery_date": date(2024, 12, 1)})) >= 2
    assert any("exceed" in m for m in validate_sale({**_good(), "amount_paid": 99999999}))
    assert validate_sale({**_good(), "payment_status": "Pending"}) != []   # paid money but status Pending


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
