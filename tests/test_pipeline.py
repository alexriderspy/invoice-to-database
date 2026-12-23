# The whole path for one file, with the model's answer faked so the tests run anywhere.
from pathlib import Path
import pytest
from PIL import Image
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from pipeline import extract, run
from pipeline.db import audit, engine, invoices, lines, meta, review_queue, save_invoice, suppliers
from test_checks import ACCOUNTS, make

@pytest.fixture(autouse=True)
def empty_database():
    meta.drop_all(engine)
    meta.create_all(engine)
    with engine.begin() as conn:
        conn.execute(insert(suppliers), [{"gstin": g, "name": "Shree", "bank_account": b} for g, b in ACCOUNTS.items()])

def rows(table):
    with engine.connect() as conn:
        return conn.execute(select(table)).fetchall()

def answer(monkeypatch, inv):
    monkeypatch.setattr(run, "extract", lambda path: (inv, {"seconds": 0}))

def test_good_invoice_is_saved_with_its_lines(monkeypatch):
    answer(monkeypatch, make())
    assert run.process(Path("a.pdf"))[0] == []
    assert len(rows(invoices)) == 1 and len(rows(lines)) == 1 and rows(audit)[0].action == "saved"

def test_changed_bank_account_waits_for_a_person(monkeypatch):
    answer(monkeypatch, make(bank_account="91870000000000"))
    assert run.process(Path("a.pdf"))[0]
    assert rows(invoices) == [] and rows(review_queue)[0].status == "pending"

def test_copy_of_a_waiting_invoice_is_caught_too(monkeypatch):
    answer(monkeypatch, make(uncertain_fields=["total_amount"]))
    run.process(Path("a.pdf"))
    answer(monkeypatch, make())
    assert any("already" in p for p in run.process(Path("b.pdf"))[0])

def test_two_copies_in_the_same_second_save_only_one(monkeypatch):
    answer(monkeypatch, make())
    monkeypatch.setattr(run, "invoices_seen", set)       # both checks ran before either was saved
    assert run.process(Path("a.pdf"))[0] == []
    assert "already" in run.process(Path("b.pdf"))[0][0]
    assert len(rows(invoices)) == 1 and len(rows(review_queue)) == 1

def test_nothing_readable_waits_for_a_person(monkeypatch):
    answer(monkeypatch, None)
    assert run.process(Path("a.pdf"))[0] == ["The model couldn't read this file"]

def test_database_refuses_a_second_copy_and_keeps_no_half_of_it():
    save_invoice(make(), "a.pdf")
    with pytest.raises(IntegrityError):
        save_invoice(make(), "b.pdf")
    assert len(rows(invoices)) == 1 and len(rows(lines)) == 1

def test_answer_that_breaks_the_form_becomes_none(monkeypatch, tmp_path):
    monkeypatch.setattr(extract, "read_text", lambda path: "")
    monkeypatch.setattr(extract, "chat_json", lambda messages, schema: ('{"supplier_name": "x"}', {}))
    assert extract.extract(tmp_path / "a.pdf")[0] is None

def test_blank_photo_gives_empty_text(tmp_path):
    Image.new("RGB", (400, 400), "white").save(tmp_path / "blank.jpg")
    assert extract.read_text(tmp_path / "blank.jpg") == ""
