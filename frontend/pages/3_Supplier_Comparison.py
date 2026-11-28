"""
3_Supplier_Comparison.py

Specialist view for Multi-Supplier Comparison & Ranking.
Uses agents.supplier_agent.run_supplier_comparison to compute rankings and comparison matrices.
"""

import sys
from pathlib import Path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from frontend.theme import apply_theme, render_header, get_badge_html
from frontend.sample_data import SAMPLE_SUPPLIERS
from agents.supplier_agent import run_supplier_comparison

def render_supplier_comparison_page():
    apply_theme()
    render_header(
        "Multi-Supplier Comparison & Ranking Matrix",
        "Compare multiple suppliers side-by-side across evaluation dimensions with category weighting and tie-breakers.",
    )

    st.markdown("<div class='section-card'><h3>Selection & Configuration</h3>", unsafe_allow_html=True)
    col1, col2 = st.columns([2, 1])

    with col1:
        selected_suppliers = st.multiselect(
            "Select Suppliers to Compare:",
            options=[s["supplier_name"] for s in SAMPLE_SUPPLIERS],
            default=[s["supplier_name"] for s in SAMPLE_SUPPLIERS[:3]],
        )

    with col2:
        category = st.selectbox(
            "Procurement Category Weighting:",
            ["general_commodities", "direct_materials", "logistics_services", "software_it", "critical_components"],
        )
    st.markdown("</div>", unsafe_allow_html=True)

    if len(selected_suppliers) >= 2:
        chosen_inputs = [s for s in SAMPLE_SUPPLIERS if s["supplier_name"] in selected_suppliers]

        with st.spinner("Computing Multi-Supplier Weighted Rankings..."):
            report = run_supplier_comparison(chosen_inputs, category=category)

        rankings = report["rankings"]
        matrix = report["comparison_matrix"]

        # Ranking Summary Cards
        st.markdown("<div class='section-card'><h3>Supplier Ranking Overview</h3>", unsafe_allow_html=True)
        r_cols = st.columns(len(rankings))
        for idx, r in enumerate(rankings):
            with r_cols[idx]:
                st.markdown(f"### Rank #{r['rank']}")
                st.markdown(f"**{r['supplier_name']}**")
                st.metric("Composite Score", f"{r['composite_score']:.1f}")
                st.markdown(get_badge_html(r["recommendation_tier"]), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Comparative Visualization
        c1, c2 = st.columns([1, 1])

        with c1:
            st.markdown("<div class='section-card'><h3>Dimension Scores by Supplier</h3>", unsafe_allow_html=True)
            df_matrix = pd.DataFrame(matrix)
            df_matrix.index.name = "Dimension"
            df_plot = df_matrix.reset_index().melt(id_vars="Dimension", var_name="Supplier ID", value_name="Score")
            
            # Map supplier IDs to names for readability
            id_to_name = {s["supplier_id"]: s["supplier_name"] for s in chosen_inputs}
            df_plot["Supplier"] = df_plot["Supplier ID"].map(id_to_name)

            fig_bar = px.bar(
                df_plot,
                x="Dimension",
                y="Score",
                color="Supplier",
                barmode="group",
                color_discrete_sequence=["#7C3AED", "#A855F7", "#C084FC", "#4C1D95"],
                height=340,
            )
            fig_bar.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=20, r=20, t=20, b=20),
            )
            st.plotly_chart(fig_bar, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with c2:
            st.markdown("<div class='section-card'><h3>Overlay Radar Comparison</h3>", unsafe_allow_html=True)
            fig_radar = go.Figure()
            colors = ["#7C3AED", "#A855F7", "#C084FC", "#4C1D95"]
            
            dims = list(matrix.keys())
            for idx, s in enumerate(chosen_inputs):
                sid = s["supplier_id"]
                scores_val = [matrix[d].get(sid, 0.0) for d in dims]
                fig_radar.add_trace(go.Scatterpolar(
                    r=scores_val + [scores_val[0]],
                    theta=[d.title() for d in dims] + [dims[0].title()],
                    name=s["supplier_name"],
                    line=dict(color=colors[idx % len(colors)], width=2),
                ))

            fig_radar.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                margin=dict(l=40, r=40, t=20, b=20),
                height=340,
            )
            st.plotly_chart(fig_radar, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        # Tie Breaker & Details
        if report.get("tie_breaker_applied"):
            st.warning(f"ℹ️ **Tie Breaker Applied**: {report.get('tie_breaker_details')}")

    else:
        st.info("Please select at least 2 suppliers above to run the comparative matrix analysis.")

if __name__ == "__main__":
    st.set_page_config(page_title="Supplier Comparison | SourceWise AI", page_icon="📊", layout="wide")
    render_supplier_comparison_page()
