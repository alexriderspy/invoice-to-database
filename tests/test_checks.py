# One good invoice, then the same invoice with one thing wrong.
import pytest
from pipeline.schema import Invoice
from pipeline.validate import needs_review, validate

ACCOUNTS = {"27AAKFS5678G1Z2": "50200055667788"}

def make(**changes):
    line = {"description": "Impeller", "quantity": 2, "unit_price": 1000, "taxable_value": 2000, "gst_rate": 18}
    good = {"supplier_name": "Shree Motors & Winding", "supplier_gstin": "27AAKFS5678G1Z2",
            "buyer_gstin": "27AAACV9876K1Z3", "invoice_number": "SHR/1", "invoice_date": "2026-10-03",
            "line_items": [line], "cgst": 180, "sgst": 180, "total_amount": 2360, "bank_account": "50200055667788"}
    return Invoice(**{**good, **changes})

def test_a_good_invoice_has_no_problems():
    assert validate(make(), ACCOUNTS, set()) == []

@pytest.mark.parametrize("changes, words", [
    ({"total_amount": 2860}, "doesn't match"),
    ({"supplier_gstin": "27AAKFS5678G1Z"}, "valid format"),
    ({"supplier_gstin": "27AABCX0000E1Z5"}, "supplier list"),
    ({"bank_account": "91870000000000"}, "isn't the one we have"),
    ({"bank_account": None}, "isn't the one we have"),
    ({"igst": 360, "cgst": 0, "sgst": 0}, "Same-state"),
    ({"invoice_date": "3 Oct"}, "isn't a YYYY-MM-DD date"),
])
def test_one_wrong_thing_is_caught(changes, words):
    assert any(words in p for p in validate(make(**changes), ACCOUNTS, set()))

def test_wrong_line_is_caught():
    line = {"description": "Impeller", "quantity": 2, "unit_price": 1000, "taxable_value": 2100, "gst_rate": 18}
    assert any("is not 2100" in p for p in validate(make(line_items=[line], total_amount=2460), ACCOUNTS, set()))

def test_same_invoice_twice_is_caught():
    assert any("already" in p for p in validate(make(), ACCOUNTS, {("27AAKFS5678G1Z2", "SHR/1")}))

def test_unsure_or_unreadable_goes_to_a_person():
    assert needs_review(None, [])
    assert needs_review(make(uncertain_fields=["total_amount"]), [])
    assert not needs_review(make(), [])

def test_account_number_keeps_only_the_digits():
    assert make(bank_account="A/cNo:50200055667788").bank_account == "50200055667788"
    assert make(bank_account="on request").bank_account is None
