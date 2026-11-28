"""
6_Negotiation_Strategy.py

Specialist view for Procurement Negotiation Strategy & Pricing Objectives.
Displays BATNA strength, Kraljic Matrix positioning, Give-Get concession trade-offs, and target pricing.
Delegates logic to agents.negotiation_agent.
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
from agents.negotiation_agent import run_negotiation_strategy, run_negotiation_comparison

def render_negotiation_strategy_page():
    apply_theme()
    render_header(
        "Procurement Negotiation Strategy & Concession Planner",
        "Formulate data-driven negotiation plans, leverage positioning (Kraljic matrix), BATNA strength, target pricing, and Give-Get trade-offs.",
    )

    st.markdown("<div class='section-card'><h3>Negotiation Inputs</h3>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        sel_name = st.selectbox("Select Target Supplier:", [s["supplier_name"] for s in SAMPLE_SUPPLIERS])
        sel_sup = next(s for s in SAMPLE_SUPPLIERS if s["supplier_name"] == sel_name)
        quoted_price = st.number_input("Quoted Unit Price ($ USD)", min_value=0.1, value=45.00)
    with c2:
        benchmark_price = st.number_input("Benchmark Target Unit Price ($ USD)", min_value=0.1, value=40.00)
        annual_vol = st.number_input("Annual Contract Volume (Units)", min_value=1, value=25000)
    with c3:
        mkt_struct = st.selectbox("Market Structure", ["competitive", "buyers_market", "oligopoly", "monopoly"])
        switch_cost = st.selectbox("Switching Cost Level", ["low", "medium", "high", "prohibitive"])
        has_alt = st.checkbox("Alternative Supplier Available", True)
        alt_price = st.number_input("Alternative Supplier Unit Price ($ USD)", min_value=0.0, value=42.00)

    st.markdown("</div>", unsafe_allow_html=True)

    neg_payload = {
        "supplier_id": sel_sup["supplier_id"],
        "supplier_name": sel_sup["supplier_name"],
        "quoted_unit_price": quoted_price,
        "benchmark_unit_price": benchmark_price,
        "annual_volume": annual_vol,
        "total_contract_value": quoted_price * annual_vol,
        "supplier_score": sel_sup["scores"]["quality"],
        "market_structure": mkt_struct,
        "switching_cost_level": switch_cost,
        "has_alternative_supplier": has_alt,
        "alternative_unit_price": alt_price if has_alt else 0.0,
    }

    with st.spinner("Formulating Negotiation Strategy Plan..."):
        plan = run_negotiation_strategy(neg_payload)

    lev = plan["leverage"]
    batna = plan["batna"]
    obj = plan["objectives"]

    # 1. Strategy Overview Cards
    st.markdown("<div class='section-card'>", unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Net Leverage", lev["net_leverage"].replace('_', ' ').title())
    with m2:
        st.metric("Kraljic Quadrant", lev["kraljic_quadrant"])
    with m3:
        st.metric("BATNA Strength", batna["batna_strength"])
    with m4:
        st.metric("Target Total Savings", f"${obj['total_target_savings_usd']:,.2f}")
    st.markdown("</div>", unsafe_allow_html=True)

    # 2. Target Pricing & Kraljic Matrix Row
    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.markdown("<div class='section-card'><h3>Target Pricing Benchmarks</h3>", unsafe_allow_html=True)
        st.write(f"**Quoted Unit Price**: ${quoted_price:.2f}")
        st.write(f"🎯 **Target Unit Price**: `${obj['target_unit_price']:.2f}`")
        st.write(f"⚡ **Stretch Target Price**: `${obj['stretch_target_price']:.2f}`")
        st.write(f"🛑 **Walk-Away Price Ceiling**: `${obj['walk_away_price']:.2f}`")
        
        st.markdown("<br>**Recommended Opening Move:**", unsafe_allow_html=True)
        st.info(plan["recommended_opening_move"])
        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown("<div class='section-card'><h3>Kraljic Portfolio Matrix</h3>", unsafe_allow_html=True)
        # Scatter visualization for Kraljic quadrant positioning
        quad_df = pd.DataFrame([
            {"Quadrant": "Leverage", "Financial Impact": 8, "Supply Risk": 2},
            {"Quadrant": "Strategic", "Financial Impact": 8, "Supply Risk": 8},
            {"Quadrant": "Non-Critical", "Financial Impact": 2, "Supply Risk": 2},
            {"Quadrant": "Bottleneck", "Financial Impact": 2, "Supply Risk": 8},
        ])
        fig_quad = px.scatter(
            quad_df,
            x="Supply Risk",
            y="Financial Impact",
            text="Quadrant",
            color="Quadrant",
            color_discrete_sequence=["#7C3AED", "#4C1D95", "#C084FC", "#A855F7"],
            height=300,
        )
        fig_quad.update_traces(marker=dict(size=30))
        fig_quad.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=20, b=20),
            showlegend=False,
        )
        st.plotly_chart(fig_quad, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # 3. Give-Get Concession Plan Table
    st.markdown("<div class='section-card'><h3>Give-Get Concession Trade-off Plan</h3>", unsafe_allow_html=True)
    concessions = plan.get("concession_plan", [])
    if concessions:
        df_conc = pd.DataFrame(concessions)
        st.dataframe(df_conc, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

if __name__ == "__main__":
    st.set_page_config(page_title="Negotiation Strategy | SourceWise AI", page_icon="🤝", layout="wide")
    render_negotiation_strategy_page()
