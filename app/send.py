# app/send.py
from datetime import datetime
from pathlib import Path
import streamlit as st
from pipeline.run import process

st.title("Send an invoice")
upload = st.file_uploader("A PDF, or a photo from your phone", type=["pdf", "jpg", "jpeg", "png"])
if upload and st.button("Check it", type="primary"):
    suffix = Path(upload.name).suffix.lower()
    path = Path("data/invoices") / f"sent_{datetime.now():%Y%m%d_%H%M%S_%f}{suffix}"
    path.write_bytes(upload.getvalue())
    with st.spinner("Reading it..."):
        problems, seconds = process(path)
    if problems:
        st.error("Sent to a person to check")
        for problem in problems:
            st.write("- " + problem)
    else:
        st.success(f"Saved. Everything checked out ({seconds} s).")
