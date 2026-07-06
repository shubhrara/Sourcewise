"""
5_Risk_Assessment.py

Specialist view for 10-Dimension Supplier Risk Assessment & Mitigation.
Generates risk matrices, likelihood vs impact grids, heatmaps, and mitigation action plans.
Delegates evaluation to agents.risk_agent.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px

from frontend.theme import apply_theme, render_header, get_badge_html
from frontend.sample_data import SAMPLE_SUPPLIERS
from agents.risk_agent import run_risk_assessment, run_risk_comparison

def render_risk_assessment_page():
    apply_theme()
    render_header(
        "Supplier Risk Assessment & Heatmap Analysis",
        "Comprehensive 10-dimension risk scoring: financial, operational, geographic, geopolitical, ESG, compliance, cybersecurity, and disaster exposure.",
    )

    st.markdown("<div class='section-card'><h3>Risk Target Selection</h3>", unsafe_allow_html=True)
    selected_names = st.multiselect(
        "Select Suppliers to Assess Risk:",
        options=[s["supplier_name"] for s in SAMPLE_SUPPLIERS],
        default=[s["supplier_name"] for s in SAMPLE_SUPPLIERS],
    )
    st.markdown("</div>", unsafe_allow_html=True)

    if selected_names:
        selected_inputs = [s for s in SAMPLE_SUPPLIERS if s["supplier_name"] in selected_names]

        with st.spinner("Executing Risk Engine Assessment..."):
            risk_report = run_risk_comparison(selected_inputs)

        assessments = risk_report["assessments"]
        heat_map = risk_report["risk_heat_map"]

        # Risk Summary Banner
        st.markdown("<div class='section-card'><h3>Risk Profile Overview</h3>", unsafe_allow_html=True)
        r_cols = st.columns(len(assessments))
        for idx, a in enumerate(assessments):
            with r_cols[idx]:
                st.markdown(f"**{a['supplier_name']}**")
                st.metric("Overall Risk Score", f"{a['overall_risk_score']:.0f} / 100", f"Max Sev: {a['max_severity']}")
                st.markdown(get_badge_html(a['overall_risk_rating']), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Interactive Risk Heatmap Chart
        st.markdown("<div class='section-card'><h3>10-Dimension Risk Heatmap Matrix</h3>", unsafe_allow_html=True)
        
        df_heatmap = pd.DataFrame(heat_map)
        df_heatmap.index.name = "Dimension"
        
        # Map supplier IDs to names for column headers
        id_to_name = {s["supplier_id"]: s["supplier_name"] for s in selected_inputs}
        df_heatmap.rename(columns=id_to_name, inplace=True)

        fig_heat = px.imshow(
            df_heatmap,
            labels=dict(x="Supplier", y="Risk Dimension", color="Risk Score"),
            x=df_heatmap.columns,
            y=[d.replace('_', ' ').title() for d in df_heatmap.index],
            color_continuous_scale="Purples",
            aspect="auto",
            height=420,
        )
        fig_heat.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=20, b=20),
        )
        st.plotly_chart(fig_heat, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Individual Supplier Risk Inspector
        st.markdown("<div class='section-card'><h3>Detailed Risk Drivers & Mitigations</h3>", unsafe_allow_html=True)
        inspected_name = st.selectbox(
            "Inspect Detailed Mitigations for Supplier:",
            options=[a["supplier_name"] for a in assessments],
        )

        inspected_assessment = next(a for a in assessments if a["supplier_name"] == inspected_name)

        c1, c2 = st.columns([1, 1])

        with c1:
            st.markdown("#### 🚨 Top Risk Drivers")
            for factor in inspected_assessment["top_risk_factors"]:
                st.error(f"• {factor}")

        with c2:
            st.markdown("#### 🛡️ Recommended Mitigations")
            for mit in inspected_assessment["key_mitigations"]:
                st.success(f"• {mit}")

        st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="Risk Assessment | SourceWise AI", page_icon="🛡️", layout="wide")
    render_risk_assessment_page()
