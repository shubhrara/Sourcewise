"""
1_Dashboard.py

Executive Procurement Dashboard view.
Displays high-level KPIs, supplier score distributions, risk flags, active RFQs, and quick actions.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
import plotly.express as px
import pandas as pd

from frontend.theme import apply_theme, render_header, render_metric_card, get_badge_html
from frontend.sample_data import SAMPLE_SUPPLIERS, SAMPLE_RFQ_DATA
from agents.supplier_agent import run_supplier_profile, run_supplier_scoring
from agents.risk_agent import run_risk_assessment

def render_dashboard_page():
    apply_theme()
    render_header(
        "SourceWise Executive Procurement Dashboard",
        "Real-time visibility into supplier scorecards, RFQ evaluations, risk signals, and AI recommendations.",
    )

    # 1. Calculate Dashboard KPIs
    total_suppliers = len(SAMPLE_SUPPLIERS)
    all_scores = [s["scores"]["quality"] * 0.25 + s["scores"]["delivery"] * 0.25 + s["scores"]["capacity"] * 0.20 + s["scores"]["financial"] * 0.15 + s["scores"]["compliance"] * 0.15 for s in SAMPLE_SUPPLIERS]
    avg_score = sum(all_scores) / len(all_scores) if all_scores else 0.0

    high_risk_count = sum(1 for s in SAMPLE_SUPPLIERS if s.get("geographic_risk_score", 0) > 5.0 or s.get("regulatory_violations_last_3y", 0) > 1 or s.get("single_source_risk", False))
    active_rfqs = 1

    # 2. Render Metric Cards Row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card("Total Suppliers Evaluated", str(total_suppliers), "+2 new this month")
    with col2:
        render_metric_card("Average Composite Score", f"{avg_score:.1f} / 100", "Tier: Approved Target")
    with col3:
        render_metric_card("High Risk Suppliers", str(high_risk_count), "Requires ongoing monitoring")
    with col4:
        render_metric_card("Active RFQ Sourcing Bids", str(active_rfqs), "Total spend: $1.05M USD")

    st.markdown("<br>", unsafe_allow_html=True)

    # 3. Analytics Charts & Distributions
    col_chart1, col_chart2 = st.columns([1, 1])

    with col_chart1:
        st.markdown("<div class='section-card'><h3>Supplier Performance Distribution</h3>", unsafe_allow_html=True)
        df_scores = pd.DataFrame([
            {
                "Supplier": s["supplier_name"],
                "Quality": s["scores"]["quality"],
                "Delivery": s["scores"]["delivery"],
                "Capacity": s["scores"]["capacity"],
                "Financial": s["scores"]["financial"],
                "Compliance": s["scores"]["compliance"],
            }
            for s in SAMPLE_SUPPLIERS
        ])
        fig_bar = px.bar(
            df_scores,
            x="Supplier",
            y=["Quality", "Delivery", "Capacity", "Financial", "Compliance"],
            barmode="group",
            color_discrete_sequence=["#7C3AED", "#A855F7", "#C084FC", "#E9D5FF", "#4C1D95"],
            height=320,
        )
        fig_bar.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_bar, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_chart2:
        st.markdown("<div class='section-card'><h3>Procurement Spend by Region</h3>", unsafe_allow_html=True)
        df_spend = pd.DataFrame([
            {"Region": s["region"], "Revenue_USD": s["annual_revenue_usd"]}
            for s in SAMPLE_SUPPLIERS
        ]).groupby("Region").sum().reset_index()

        fig_pie = px.pie(
            df_spend,
            names="Region",
            values="Revenue_USD",
            color_discrete_sequence=["#7C3AED", "#A855F7", "#C084FC", "#4C1D95"],
            hole=0.45,
            height=320,
        )
        fig_pie.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=20, b=20),
        )
        st.plotly_chart(fig_pie, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # 4. Recent Supplier Overview & Quick Actions Table
    st.markdown("<div class='section-card'><h3>Active Sourcing Directory & Quick Actions</h3>", unsafe_allow_html=True)
    
    rows_data = []
    for s in SAMPLE_SUPPLIERS:
        rows_data.append({
            "ID": s["supplier_id"],
            "Supplier Name": s["supplier_name"],
            "Country": s["country"],
            "Credit Rating": s["credit_rating"],
            "OTD %": f"{s['on_time_delivery_pct']}%",
            "Defect Rate": f"{s['defect_rate_pct']}%",
            "Status": "Preferred" if s["scores"]["quality"] >= 90 else "Approved",
        })
    df_rows = pd.DataFrame(rows_data)
    st.dataframe(df_rows, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="Dashboard | SourceWise AI", page_icon="⚡", layout="wide")
    render_dashboard_page()
