"""
7_Procurement_Recommendation.py

Executive view for generating and exporting consolidated Procurement Reports & Award Recommendations.
Uses agents.recommendation_agent.run_procurement_report to synthesize findings into publication-ready Markdown.
Supports downloading as Markdown (.md), HTML (.html), or printing.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
import pandas as pd

from frontend.theme import apply_theme, render_header, get_badge_html
from frontend.sample_data import SAMPLE_SUPPLIERS
from agents.recommendation_agent import run_procurement_report

def render_procurement_recommendation_page():
    apply_theme()
    render_header(
        "Executive Procurement Recommendation & Award Report",
        "Synthesize specialist findings (supplier profiles, scorecards, RFQ commercial terms, risk evaluations, negotiation strategies) into a consolidated report.",
    )

    st.markdown("<div class='section-card'><h3>Report Configuration</h3>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        rep_id = st.text_input("Report Reference ID", "REP-2026-MICROCHIP")
        rep_title = st.text_input("Report Title", "Microcontroller Sourcing Award Recommendation")
    with c2:
        category = st.text_input("Category", "Direct Materials — Semiconductors")
        author = st.text_input("Author", "SourceWise AI Procurement Analyst")
    with c3:
        version = st.text_input("Version", "1.0")
        created_date = st.text_input("Date", "2026-07-06")

    st.markdown("</div>", unsafe_allow_html=True)

    metadata = {
        "report_id": rep_id,
        "title": rep_title,
        "category": category,
        "author": author,
        "version": version,
        "created_date": created_date,
    }

    # Synthesize consolidated suppliers payload from demo dataset
    consolidated_suppliers = []
    for idx, s in enumerate(SAMPLE_SUPPLIERS):
        unit_price = 40.00 if idx == 0 else (44.20 if idx == 1 else 36.50)
        target_price = 38.00 if idx == 0 else (42.00 if idx == 1 else 35.00)
        
        consolidated_suppliers.append({
            "supplier_id": s["supplier_id"],
            "supplier_name": s["supplier_name"],
            "country": s["country"],
            "scorecard_score": float(s["scores"]["quality"]),
            "scorecard_label": "Excellent" if s["scores"]["quality"] >= 90 else "Good",
            "rfq_unit_price": unit_price,
            "rfq_total_cost": unit_price * 25000,
            "rfq_lead_time_days": 18 if idx == 0 else 35,
            "rfq_compliance_tier": "Qualified" if idx in (0, 1) else "Conditionally Qualified",
            "overall_risk_score": float(s["geographic_risk_score"] * 10.0),
            "overall_risk_rating": "Low" if idx == 0 else ("Medium" if idx == 1 else "High"),
            "negotiation_target_price": target_price,
            "negotiation_walk_away": unit_price * 1.02,
            "net_leverage": "buyer_dominant" if idx == 0 else "balanced",
            "strengths": [f"High quality score ({s['scores']['quality']})", f"ISO certifications ({', '.join(s['certifications'][:2])})"],
            "weaknesses": ["Minor geographic lead time risk"] if idx != 0 else [],
        })

    with st.spinner("Executing Recommendation Agent Report Synthesis..."):
        report_output = run_procurement_report(metadata, consolidated_suppliers)

    rec = report_output["recommendation"]
    md_content = report_output["markdown_content"]

    # Executive Award Banner
    st.markdown("<div class='section-card'>", unsafe_allow_html=True)
    ec1, ec2, ec3, ec4 = st.columns(4)
    with ec1:
        st.markdown(f"🏆 **Recommended Awardee**")
        st.subheader(rec["recommended_winner_name"])
    with ec2:
        st.markdown("📋 **Award Structure**")
        st.subheader(rec["award_type"])
    with ec3:
        st.markdown("💰 **Contract Value**")
        st.subheader(f"${rec['contract_value_usd']:,.2f}")
    with ec4:
        st.markdown("🔒 **Required Approval**")
        st.subheader(rec["approval_level_required"])
    st.markdown("</div>", unsafe_allow_html=True)

    # Export & Download Controls
    st.markdown("<div class='section-card'><h3>Export Options</h3>", unsafe_allow_html=True)
    d_col1, d_col2, d_col3 = st.columns(3)

    with d_col1:
        st.download_button(
            label="📄 Download Report as Markdown (.md)",
            data=md_content,
            file_name=f"{metadata['report_id']}_Procurement_Report.md",
            mime="text/markdown",
            use_container_width=True,
        )

    with d_col2:
        html_wrapper = f"<html><head><meta charset='utf-8'><title>{metadata['title']}</title><style>body{{font-family:sans-serif;padding:30px;line-height:1.6;}}</style></head><body>{md_content.replace(chr(10), '<br>')}</body></html>"
        st.download_button(
            label="🌐 Download Report as HTML / Print",
            data=html_wrapper,
            file_name=f"{metadata['report_id']}_Procurement_Report.html",
            mime="text/html",
            use_container_width=True,
        )

    with d_col3:
        st.info("💡 Tip: Open the HTML download and select 'Print to PDF' in your browser for PDF export.")

    st.markdown("</div>", unsafe_allow_html=True)

    # Render Publication-Ready Markdown Report
    st.markdown("<div class='section-card'><h3>Executive Procurement Report Render</h3>", unsafe_allow_html=True)
    st.markdown(md_content)
    st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="Procurement Recommendation | SourceWise AI", page_icon="📜", layout="wide")
    render_procurement_recommendation_page()
