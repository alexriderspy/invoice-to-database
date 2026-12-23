# app/main.py
import streamlit as st

st.set_page_config(page_title="Invoices", layout="wide")
st.navigation([st.Page("send.py", title="Send"), st.Page("review.py", title="Review")]).run()
