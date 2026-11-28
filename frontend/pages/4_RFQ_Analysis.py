"""
4_RFQ_Analysis.py

Specialist view for Request for Quotation (RFQ) analysis and quote matrices.
Allows uploading RFQ documents and supplier quotes.
Delegates evaluation to agents.rfq_agent.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import json
import streamlit as st
import pandas as pd
import plotly.express as px

from frontend.theme import apply_theme, render_header, get_badge_html
from frontend.sample_data import SAMPLE_RFQ_DATA
from agents.rfq_agent import run_rfq_analysis, run_rfq_comparison

def render_rfq_analysis_page():
    apply_theme()
    render_header(
        "RFQ Quote Analysis & Compliance Matrix",
        "Audit supplier quote submissions against RFQ requirements for completeness, commercial terms, technical specs, and delivery feasibility.",
    )

    st.markdown("<div class='section-card'><h3>RFQ Data Source</h3>", unsafe_allow_html=True)
    rfq_source = st.radio(
        "Select RFQ Input:",
        ["Preset Microcontroller RFQ", "Upload Custom RFQ JSON"],
        horizontal=True,
    )

    rfq_doc = None
    quotes_list = []

    if rfq_source == "Preset Microcontroller RFQ":
        rfq_doc = SAMPLE_RFQ_DATA["rfq_document"]
        quotes_list = SAMPLE_RFQ_DATA["quotes"]
    else:
        uploaded = st.file_uploader("Upload RFQ & Quotes JSON Package", type=["json"])
        if uploaded:
            try:
                pkg = json.load(uploaded)
                rfq_doc = pkg.get("rfq_document")
                quotes_list = pkg.get("quotes", [])
                st.success("RFQ Package loaded successfully.")
            except Exception as e:
                st.error(f"Error parsing uploaded JSON: {e}")

    st.markdown("</div>", unsafe_allow_html=True)

    if rfq_doc and quotes_list:
        with st.spinner("Executing RFQ Agent Evaluation & Matrix Analysis..."):
            comparison_report = run_rfq_comparison(rfq_doc, quotes_list)

        evaluations = comparison_report["evaluations"]
        rankings = comparison_report["rankings"]
        matrix = comparison_report["comparison_matrix"]

        # RFQ Summary Banner
        st.markdown("<div class='section-card'>", unsafe_allow_html=True)
        fc1, fc2, fc3, fc4 = st.columns(4)
        with fc1:
            st.metric("RFQ Title", rfq_doc["title"])
        with fc2:
            st.metric("Target Unit Price", f"${rfq_doc['target_unit_price']:.2f}")
        with fc3:
            st.metric("Target Lead Time", f"{rfq_doc['target_lead_time_days']} days")
        with fc4:
            st.metric("Quotes Analyzed", str(len(quotes_list)))
        st.markdown("</div>", unsafe_allow_html=True)

        # Ranked Supplier Summaries
        st.markdown("<div class='section-card'><h3>Supplier Quote Rankings & Best Performers</h3>", unsafe_allow_html=True)
        b1, b2, b3 = st.columns(3)
        with b1:
            st.success(f"🏆 **Best Overall Supplier**: {comparison_report['best_overall_supplier']}")
        with b2:
            st.info(f"💰 **Best Commercial Offer**: {comparison_report['best_commercial_supplier']}")
        with b3:
            st.info(f"⚙️ **Best Technical Offer**: {comparison_report['best_technical_supplier']}")

        st.markdown("<br>", unsafe_allow_html=True)
        
        # Rankings Table
        df_rankings = pd.DataFrame(rankings)
        st.dataframe(df_rankings, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Individual Quote Analysis Tabs
        st.markdown("<div class='section-card'><h3>Detailed Quote Audits</h3>", unsafe_allow_html=True)
        selected_quote_sup = st.selectbox(
            "Inspect Detailed Analysis for Supplier Quote:",
            options=[e["supplier_name"] for e in evaluations],
        )

        selected_eval = next(e for e in evaluations if e["supplier_name"] == selected_quote_sup)

        q_col1, q_col2 = st.columns([1, 1])

        with q_col1:
            st.markdown(f"#### Commercial & Delivery Breakdown (`{selected_eval['quote_id']}`)")
            comm = selected_eval["commercial_eval"]
            deliv = selected_eval["delivery_eval"]
            
            st.write(f"- **Unit Price**: ${comm['unit_price']:.2f} (Variance vs Target: `{comm['price_variance_pct']:+.1f}%`)")
            st.write(f"- **Total Contract Cost**: ${comm['total_cost']:,.2f}")
            st.write(f"- **Payment Term Score**: {comm['payment_term_score']} / 100 ({comm['payment_term_comment']})")
            st.write(f"- **Quoted Lead Time**: {deliv['quoted_lead_time_days']} days ({deliv['delivery_comment']})")
            st.write(f"- **MOQ Compliance**: {'✅ Passed' if comm['moq_compliance'] else '❌ Exceeds Target'}")

        with q_col2:
            st.markdown("#### Technical & Completeness Audit")
            comp = selected_eval["completeness"]
            tech = selected_eval["technical_eval"]
            
            st.write(f"- **Completeness %**: {comp['completeness_pct']}%")
            st.write(f"- **Compliance Status**: {get_badge_html(selected_eval['recommendation_tier'])}", unsafe_allow_html=True)
            st.write(f"- **Reasoning**: {selected_eval['recommendation_reason']}")

            if comp["missing_mandatory_fields"]:
                st.warning(f"⚠️ **Missing Mandatory Fields**: {', '.join(comp['missing_mandatory_fields'])}")
            if comp["ambiguities_detected"]:
                st.info(f"ℹ️ **Ambiguities Detected**: {', '.join(comp['ambiguities_detected'])}")

        st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="RFQ Analysis | SourceWise AI", page_icon="📄", layout="wide")
    render_rfq_analysis_page()
