# app/review.py
import json
from pathlib import Path
import pypdfium2 as pdfium
import streamlit as st
from PIL import Image, ImageOps
from pydantic import ValidationError
from sqlalchemy import select, update
from pipeline.db import engine, invoices_seen, log, review_queue, save_invoice, supplier_accounts
from pipeline.schema import Invoice, LineItem
from pipeline.validate import validate

def close(item, status):
    with engine.begin() as conn:
        conn.execute(update(review_queue).where(review_queue.c.id == item.id).values(status=status))
        if status == "rejected":
            log(conn, item.source_file, "rejected", reviewer)

reviewer = st.sidebar.text_input("Your name", "")
with engine.connect() as conn:
    pending = conn.execute(select(review_queue).where(review_queue.c.status == "pending")).fetchall()
st.sidebar.write(f"{len(pending)} invoices waiting")
if not pending:
    st.success("Nothing to review.")
    st.stop()

item = st.sidebar.selectbox("Invoice", pending, format_func=lambda r: r.source_file)
left, right = st.columns([2, 3])
path = Path("data/invoices") / item.source_file
with left:
    if path.suffix == ".pdf":
        st.image(pdfium.PdfDocument(str(path))[0].render(scale=2).to_pil())
    else:
        st.image(ImageOps.exif_transpose(Image.open(path)))      # turn a phone photo the right way up
with right:
    for problem in json.loads(item.problems):
        st.error(problem)
    st.write("**What the AI read.** Fix anything that doesn't match the page.")
    data = json.loads(item.extracted)
    rows = [{name: line.get(name) for name in LineItem.model_fields} for line in data.get("line_items") or [{}]]
    lines = st.data_editor(rows, num_rows="dynamic", key=f"lines_{item.id}")
    boxes, fields = st.columns(2), {}
    for n, name in enumerate(f for f in Invoice.model_fields if f not in ("line_items", "uncertain_fields")):
        value = data.get(name)
        fields[name] = boxes[n % 2].text_input(name, "" if value is None else str(value), key=f"{name}_{item.id}") or None
    approve, reject = st.columns(2)
    if approve.button("Approve", type="primary", disabled=not reviewer):
        try:
            inv = Invoice(**fields, line_items=lines)
            still_wrong = validate(inv, supplier_accounts(), invoices_seen(include_waiting=False))
        except ValidationError as error:
            still_wrong = [f"{e['loc'][-1]}: {e['msg']}" for e in error.errors()]
        if still_wrong:
            st.warning("Can't approve yet: " + "; ".join(still_wrong))
        else:
            save_invoice(inv, item.source_file, actor=reviewer)
            close(item, "approved")
            st.rerun()
    if reject.button("Reject", disabled=not reviewer):
        close(item, "rejected")
        st.rerun()
