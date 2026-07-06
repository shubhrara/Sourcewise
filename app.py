"""
app.py

Main entry point for the SourceWise AI Procurement Analyst Streamlit Application.
Sets up page configuration, imports navigation, and routes to the selected view.
"""

import sys
from pathlib import Path

# Add project root to python path so agents and utils can be imported seamlessly
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
from frontend.theme import apply_theme, render_header
from frontend.sample_data import SAMPLE_SUPPLIERS

# Configure Streamlit Page
st.set_page_config(
    page_title="SourceWise AI | Procurement Analyst",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Apply Custom Theme
apply_theme()

# Sidebar Brand Header
with st.sidebar:
    st.markdown(
        """
        <div style="padding: 12px 0; text-align: center;">
            <h2 style="color: #A855F7; margin: 0; font-size: 22px; font-weight: 700;">SourceWise AI</h2>
            <p style="color: #94A3B8; margin: 4px 0 0 0; font-size: 12px;">Enterprise Procurement Analyst</p>
        </div>
        <hr style="border-color: #334155; margin: 16px 0;" />
        """,
        unsafe_allow_html=True,
    )
    st.info("💡 **Navigation:** Use the pages above to access Specialist Workflows.")

# Redirect home view to Dashboard
import importlib
dashboard_module = importlib.import_module("frontend.pages.1_Dashboard")
dashboard_module.render_dashboard_page()
