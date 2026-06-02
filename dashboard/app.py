import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import streamlit as st

st.set_page_config(page_title="AuditFlow", layout="wide")

st.title("AuditFlow Dashboard")
st.success("Hello World — dashboard is running")
