import pandas as pd
import streamlit as st

from config.settings import ROOT
from ui.components import error
from ui.workspace import run

pd.options.mode.copy_on_write = True
st.set_page_config(
    page_title="DataScope",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.html(ROOT / "assets/styles.css")
try:
    run()
except Exception as exc:
    error(exc)
