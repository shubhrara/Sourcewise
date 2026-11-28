"""
theme.py

Custom styling system and UI helper components for the SourceWise AI Procurement Analyst Streamlit Dashboard.
Theme: Purple and White Modern Enterprise SaaS Style.
"""

import streamlit as st


def apply_theme():
    """Inject modern Purple & White SaaS CSS styles into the Streamlit app."""
    st.markdown(
        """
        <style>
        /* Import Inter Font */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: #1E293B;
        }

        /* App Background */
        .stApp {
            background-color: #F8FAFC;
        }

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }

        section[data-testid="stSidebar"] .stMarkdown h1,
        section[data-testid="stSidebar"] .stMarkdown h2,
        section[data-testid="stSidebar"] .stMarkdown h3,
        section[data-testid="stSidebar"] .stMarkdown p,
        section[data-testid="stSidebar"] span {
            color: #F8FAFC !important;
        }

        /* Main Header Banner */
        .header-banner {
            background: linear-gradient(135deg, #6B46C1 0%, #7C3AED 50%, #4C1D95 100%);
            border-radius: 12px;
            padding: 24px 32px;
            color: white;
            margin-bottom: 24px;
            box-shadow: 0 4px 14px 0 rgba(124, 58, 237, 0.25);
        }

        .header-banner h1 {
            color: #FFFFFF !important;
            font-size: 28px;
            font-weight: 700;
            margin: 0 0 6px 0;
            letter-spacing: -0.5px;
        }

        .header-banner p {
            color: #E9D5FF !important;
            font-size: 14px;
            margin: 0;
        }

        /* Enterprise Metric Card */
        .metric-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.05);
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }

        .metric-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px 0 rgba(107, 70, 193, 0.12);
            border-color: #C084FC;
        }

        .metric-card .label {
            font-size: 13px;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
        }

        .metric-card .value {
            font-size: 28px;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }

        .metric-card .subtext {
            font-size: 12px;
            color: #7C3AED;
            font-weight: 500;
            margin-top: 6px;
        }

        /* Status Badges */
        .badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            text-align: center;
        }

        .badge-preferred {
            background-color: #D1FAE5;
            color: #065F46;
            border: 1px solid #A7F3D0;
        }

        .badge-approved {
            background-color: #DBEAFE;
            color: #1E40AF;
            border: 1px solid #BFDBFE;
        }

        .badge-monitoring {
            background-color: #FEF3C7;
            color: #92400E;
            border: 1px solid #FDE68A;
        }

        .badge-conditional {
            background-color: #FFEDD5;
            color: #9A3412;
            border: 1px solid #FED7AA;
        }

        .badge-critical, .badge-rejected {
            background-color: #FEE2E2;
            color: #991B1B;
            border: 1px solid #FCA5A5;
        }

        /* Section Container */
        .section-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.04);
        }

        .section-card h3 {
            color: #4C1D95;
            font-size: 18px;
            font-weight: 600;
            margin-top: 0;
            margin-bottom: 16px;
            border-bottom: 2px solid #F3E8FF;
            padding-bottom: 8px;
        }

        /* Primary Button Style */
        .stButton > button {
            background-color: #7C3AED !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px !important;
            padding: 10px 20px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            transition: background-color 0.2s ease !important;
        }

        .stButton > button:hover {
            background-color: #6B46C1 !important;
            box-shadow: 0 4px 12px rgba(124, 58, 237, 0.3) !important;
        }

        /* Hide Default Streamlit Header */
        header[data-testid="stHeader"] {
            background-color: transparent !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header(title: str, subtitle: str):
    """Render the standard top Purple Banner."""
    st.markdown(
        f"""
        <div class="header-banner">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, subtext: str = ""):
    """Render a styled metric card."""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="label">{label}</div>
            <div class="value">{value}</div>
            {"<div class='subtext'>" + subtext + "</div>" if subtext else ""}
        </div>
        """,
        unsafe_allow_html=True,
    )


def get_badge_html(label: str) -> str:
    """Return HTML for recommendation or tier badge."""
    lbl_lower = str(label).lower()
    if "preferred" in lbl_lower or "award winner" in lbl_lower or "excellent" in lbl_lower or "qualified" in lbl_lower:
        badge_class = "badge-preferred"
    elif "approved" in lbl_lower and "monitoring" not in lbl_lower:
        badge_class = "badge-approved"
    elif "monitoring" in lbl_lower or "secondary" in lbl_lower:
        badge_class = "badge-monitoring"
    elif "conditional" in lbl_lower or "medium" in lbl_lower:
        badge_class = "badge-conditional"
    else:
        badge_class = "badge-critical"

    return f'<span class="badge {badge_class}">{label}</span>'
