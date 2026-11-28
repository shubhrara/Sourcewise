"""
2_Supplier_Analysis.py

Specialist view for Supplier Profiling & Weighted Scorecard Analysis.
Supports Manual Form Entry, JSON Upload, and CSV Upload.
Delegates calculations to agents.supplier_agent.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import json
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from frontend.theme import apply_theme, render_header, get_badge_html
from frontend.sample_data import SAMPLE_SUPPLIERS
from agents.supplier_agent import run_supplier_profile, run_supplier_scoring, run_combined_supplier_evaluation

def render_supplier_analysis_page():
    apply_theme()
    render_header(
        "Supplier Profiling & Capability Analysis",
        "Generate comprehensive supplier profiles, dimension scorecards, risk flags, and recommendation tiers.",
    )

    # Input Method Selector
    st.markdown("<div class='section-card'><h3>Input Data Selection</h3>", unsafe_allow_html=True)
    input_method = st.radio(
        "Choose Input Method:",
        ["Preset Benchmark Suppliers", "Manual Form Entry", "Upload JSON File", "Upload CSV File"],
        horizontal=True,
    )

    supplier_payload = None

    if input_method == "Preset Benchmark Suppliers":
        selected_name = st.selectbox(
            "Select Benchmark Supplier:",
            options=[s["supplier_name"] for s in SAMPLE_SUPPLIERS],
        )
        supplier_payload = next(s for s in SAMPLE_SUPPLIERS if s["supplier_name"] == selected_name)

    elif input_method == "Manual Form Entry":
        with st.form("manual_supplier_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                sup_id = st.text_input("Supplier ID", "SUP-999")
                sup_name = st.text_input("Supplier Name", "PrecisionTech Inc.")
                country = st.text_input("Country", "United States")
                years = st.number_input("Years in Business", min_value=1, value=10)
            with c2:
                otd = st.number_input("On-Time Delivery %", 0.0, 100.0, 92.5)
                defect = st.number_input("Defect Rate %", 0.0, 100.0, 1.2)
                util = st.number_input("Capacity Utilisation %", 0.0, 100.0, 80.0)
                credit = st.selectbox("Credit Rating", ["AAA", "AA", "A", "BBB", "BB", "B", "NR"], index=2)
            with c3:
                rev = st.number_input("Annual Revenue ($ USD)", min_value=0.0, value=50_000_000.0)
                geo_risk = st.slider("Geographic Risk Score (0-10)", 0.0, 10.0, 2.5)
                violations = st.number_input("Regulatory Violations (3y)", 0, 10, 0)
                export_comp = st.checkbox("Export Control Compliant", True)

            submitted = st.form_submit_button("Run Supplier Evaluation")
            if submitted:
                supplier_payload = {
                    "supplier_id": sup_id,
                    "supplier_name": sup_name,
                    "country": country,
                    "years_in_business": years,
                    "annual_revenue_usd": rev,
                    "credit_rating": credit,
                    "on_time_delivery_pct": otd,
                    "defect_rate_pct": defect,
                    "current_utilisation_pct": util,
                    "geographic_risk_score": geo_risk,
                    "regulatory_violations_last_3y": violations,
                    "export_control_compliant": export_comp,
                }

    elif input_method == "Upload JSON File":
        uploaded_file = st.file_uploader("Upload Supplier JSON Data", type=["json"])
        if uploaded_file is not None:
            try:
                supplier_payload = json.load(uploaded_file)
                st.success("JSON data successfully loaded.")
            except Exception as e:
                st.error(f"Error parsing JSON: {e}")

    elif input_method == "Upload CSV File":
        uploaded_file = st.file_uploader("Upload Supplier CSV Data", type=["csv"])
        if uploaded_file is not None:
            try:
                df = pd.read_csv(uploaded_file)
                st.dataframe(df.head(2))
                if not df.empty:
                    supplier_payload = df.iloc[0].to_dict()
                    st.success("CSV record successfully loaded.")
            except Exception as e:
                st.error(f"Error parsing CSV: {e}")

    st.markdown("</div>", unsafe_allow_html=True)

    # Execute Analysis if Payload is Ready
    if supplier_payload:
        with st.spinner("Executing Supplier Agent Evaluation..."):
            combined_result = run_combined_supplier_evaluation(supplier_payload)
            profile_data = combined_result["profile"]
            scorecard_data = combined_result["scorecard"]

        # Results Overview Section
        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        rc1, rc2, rc3 = st.columns([2, 1, 1])

        with rc1:
            st.markdown(f"## {profile_data['supplier_name']} (`{profile_data['supplier_id']}`)")
            st.markdown(f"**Recommendation Tier**: {get_badge_html(profile_data['recommendation'])}", unsafe_allow_html=True)
            st.write(f"**Rationale**: {profile_data['recommendation_reason']}")

        with rc2:
            composite = profile_data['scores']['composite']
            st.metric("Composite Score", f"{composite:.1f} / 100", f"Label: {profile_data['labels']['overall']}")

        with rc3:
            st.metric("Data Completeness", f"{profile_data['data_completeness_pct']:.0f}%", f"Confidence: {profile_data['confidence_level']}")

        st.markdown("</div>", unsafe_allow_html=True)

        # Detailed Breakdown Tabs
        tab1, tab2, tab3, tab4 = st.columns([1, 1, 1, 1])
        
        c_left, c_right = st.columns([1, 1])

        with c_left:
            st.markdown("<div class='section-card'><h3>Radar Scorecard Analysis</h3>", unsafe_allow_html=True)
            dims = ["delivery", "quality", "capacity", "financial", "compliance"]
            scores_val = [profile_data["scores"][d] for d in dims]

            fig_radar = go.Figure()
            fig_radar.add_trace(go.Scatterpolar(
                r=scores_val + [scores_val[0]],
                theta=[d.title() for d in dims] + [dims[0].title()],
                fill='toself',
                fillcolor='rgba(124, 58, 237, 0.25)',
                line=dict(color='#7C3AED', width=2),
                name=profile_data['supplier_name'],
            ))
            fig_radar.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                showlegend=False,
                margin=dict(l=40, r=40, t=20, b=20),
                height=320,
            )
            st.plotly_chart(fig_radar, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with c_right:
            st.markdown("<div class='section-card'><h3>Strengths & Weaknesses</h3>", unsafe_allow_html=True)
            st.markdown("**Notable Strengths:**")
            strengths = scorecard_data.get("strengths", [])
            if strengths:
                for s in strengths:
                    st.markdown(f"- ✅ **{s}**")
            else:
                st.info("Performance is baseline with no exceptional dimension variance.")

            st.markdown("<br>**Key Weaknesses & Improvement Areas:**", unsafe_allow_html=True)
            weaknesses = scorecard_data.get("weaknesses", [])
            if weaknesses:
                for w in weaknesses:
                    st.markdown(f"- ⚠️ **{w}**")
            else:
                st.success("No significant weaknesses or benchmark shortfalls detected.")
            st.markdown("</div>", unsafe_allow_html=True)

        # Risk Flags Details
        st.markdown("<div class='section-card'><h3>Risk Flag & Signal Details</h3>", unsafe_allow_html=True)
        risks_dict = profile_data.get("risks", {})
        risk_cols = st.columns(len(risks_dict)) if risks_dict else [st.container()]
        
        for idx, (risk_key, risk_val) in enumerate(risks_dict.items()):
            flag = risk_val["flag"]
            severity = risk_val["severity"]
            reason = risk_val["reason"]
            status_symbol = "🔴" if flag else "🟢"
            
            with risk_cols[idx % len(risk_cols)]:
                st.markdown(f"**{status_symbol} {risk_key.replace('_', ' ').title()}**")
                st.caption(f"Severity: {severity}")
                st.write(reason)

        st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="Supplier Analysis | SourceWise AI", page_icon="🏢", layout="wide")
    render_supplier_analysis_page()
