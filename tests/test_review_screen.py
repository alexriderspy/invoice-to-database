# Clicks through the real review screen, against the empty test database.
import json
from PIL import Image
from sqlalchemy import select
from streamlit.testing.v1 import AppTest
from pipeline.db import engine, invoices, queue_for_review, review_queue
from test_checks import make
from test_pipeline import empty_database

def open_screen(tmp_path, inv, problems):
    page = tmp_path / "a.png"
    Image.new("RGB", (50, 50), "white").save(page)
    queue_for_review(inv, problems, str(page))
    screen = AppTest.from_file("../app/review.py", default_timeout=30).run()
    screen.sidebar.text_input[0].set_value("Asha").run()
    return screen

def box(screen, name):
    return next(t for t in screen.text_input if t.label == name)

def click(screen, label):
    next(b for b in screen.button if b.label == label).click().run()
    assert not screen.exception

def state():
    with engine.connect() as conn:
        return conn.execute(select(review_queue)).fetchone().status, conn.execute(select(invoices)).fetchall()

def test_a_person_can_fix_what_the_ai_misread(tmp_path):
    screen = open_screen(tmp_path, make(total_amount=2630), ["Total 2630.0 doesn't match"])
    box(screen, "total_amount").set_value("2360")
    click(screen, "Approve")
    status, saved = state()
    assert status == "approved" and saved[0].approved_by == "Asha"

def test_a_person_cannot_approve_a_new_bank_account(tmp_path):
    screen = open_screen(tmp_path, make(bank_account="91870000000000"), ["Bank account"])
    click(screen, "Approve")
    assert "isn't the one we have" in screen.warning[0].value
    assert state() == ("pending", [])

def test_an_empty_box_shows_a_message(tmp_path):
    screen = open_screen(tmp_path, make(), ["x"])
    box(screen, "total_amount").set_value("")
    click(screen, "Approve")
    assert screen.warning and state() == ("pending", [])

def test_reject_saves_nothing(tmp_path):
    screen = open_screen(tmp_path, make(), ["x"])
    click(screen, "Reject")
    assert state() == ("rejected", [])
