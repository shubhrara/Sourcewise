"""
negotiation_engine.py

Deterministic strategy engine for the negotiation_strategy_skill.
Formulates procurement negotiation strategies, leverage positioning,
BATNA assessments, target pricing benchmarks, concession plans, and tactical recommendations.

Design principles:
  - Pure Python only. No LLM calls. No API calls. No file I/O.
  - Every function is modular, documented, and independently testable.
  - Uses dataclasses for clean, type-safe structured inputs and outputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


# ---------------------------------------------------------------------------
# Section 1 — Dataclass Inputs and Outputs
# ---------------------------------------------------------------------------

@dataclass
class NegotiationInput:
    """
    Structured supplier and procurement input metrics for negotiation formulation.
    """
    supplier_id: str
    supplier_name: str
    quoted_unit_price: float
    benchmark_unit_price: float
    annual_volume: int
    total_contract_value: float = 0.0          # If 0, auto-calc quoted_unit_price * annual_volume
    supplier_score: float = 75.0               # Composite scorecard score (0-100)
    quality_score: float = 80.0
    delivery_score: float = 80.0
    market_structure: Literal["monopoly", "oligopoly", "competitive", "buyers_market"] = "competitive"
    switching_cost_level: Literal["low", "medium", "high", "prohibitive"] = "medium"
    has_alternative_supplier: bool = True
    alternative_unit_price: float = 0.0         # Price of next best alternative
    current_payment_terms_days: int = 30
    target_payment_terms_days: int = 60


@dataclass
class LeverageAnalysis:
    """
    Power balance and Kraljic portfolio positioning analysis.
    """
    buyer_power_score: float                   # 0 to 100
    supplier_power_score: float                # 0 to 100
    net_leverage: Literal["buyer_dominant", "balanced", "supplier_dominant"]
    kraljic_quadrant: Literal["Leverage", "Strategic", "Non-Critical", "Bottleneck"]
    leverage_explanation: str


@dataclass
class BATNAAssessment:
    """
    Best Alternative To a Negotiated Agreement (BATNA) assessment.
    """
    batna_strength: Literal["Strong", "Moderate", "Weak", "None"]
    batna_description: str
    batna_value_usd: float                     # Total cost fallback option


@dataclass
class NegotiationObjectives:
    """
    Target pricing and non-price negotiation objectives.
    """
    target_unit_price: float                   # Primary realistic target price
    stretch_target_price: float                 # Aggressive stretch target price
    walk_away_price: float                     # Ceiling price / BATNA threshold
    total_target_savings_usd: float
    target_payment_terms_days: int
    non_price_objectives: list[str]


@dataclass
class ConcessionPlan:
    """
    A single planned Give-Get trade-off concession.
    """
    give_item: str
    get_item: str
    concession_trigger: str
    value_impact: str


@dataclass
class NegotiationStrategyPlan:
    """
    Comprehensive, structured negotiation strategy plan.
    """
    supplier_id: str
    supplier_name: str
    leverage: LeverageAnalysis
    batna: BATNAAssessment
    objectives: NegotiationObjectives
    primary_tactics: list[str]
    concession_plan: list[ConcessionPlan]
    negotiation_priority_matrix: dict[str, str]
    recommended_opening_move: str

    def to_dict(self) -> dict[str, Any]:
        """
        Convert plan to dictionary for backward compatibility.
        """
        return {
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "leverage": {
                "buyer_power_score": self.leverage.buyer_power_score,
                "supplier_power_score": self.leverage.supplier_power_score,
                "net_leverage": self.leverage.net_leverage,
                "kraljic_quadrant": self.leverage.kraljic_quadrant,
                "leverage_explanation": self.leverage.leverage_explanation,
            },
            "batna": {
                "batna_strength": self.batna.batna_strength,
                "batna_description": self.batna.batna_description,
                "batna_value_usd": self.batna.batna_value_usd,
            },
            "objectives": {
                "target_unit_price": self.objectives.target_unit_price,
                "stretch_target_price": self.objectives.stretch_target_price,
                "walk_away_price": self.objectives.walk_away_price,
                "total_target_savings_usd": self.objectives.total_target_savings_usd,
                "target_payment_terms_days": self.objectives.target_payment_terms_days,
                "non_price_objectives": self.objectives.non_price_objectives,
            },
            "primary_tactics": self.primary_tactics,
            "concession_plan": [
                {
                    "give_item": c.give_item,
                    "get_item": c.get_item,
                    "concession_trigger": c.concession_trigger,
                    "value_impact": c.value_impact,
                }
                for c in self.concession_plan
            ],
            "negotiation_priority_matrix": self.negotiation_priority_matrix,
            "recommended_opening_move": self.recommended_opening_move,
        }


@dataclass
class NegotiationComparisonReport:
    """
    Comparison report across multiple supplier negotiation strategies.
    """
    strategies: list[NegotiationStrategyPlan]
    summary_table: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """
        Convert report to dictionary for backward compatibility.
        """
        return {
            "strategies": [s.to_dict() for s in self.strategies],
            "summary_table": self.summary_table,
        }


# ---------------------------------------------------------------------------
# Section 2 — Leverage & Kraljic Evaluation Engine
# ---------------------------------------------------------------------------

def evaluate_leverage(inp: NegotiationInput) -> LeverageAnalysis:
    """
    Calculate buyer power score, supplier power score, net leverage, and Kraljic quadrant.
    """
    contract_val = inp.total_contract_value if inp.total_contract_value > 0 else (inp.quoted_unit_price * inp.annual_volume)

    # 1. Buyer Power Calculations (0 to 100)
    spend_pts = 25.0 if contract_val >= 1_000_000 else (20.0 if contract_val >= 250_000 else (15.0 if contract_val >= 50_000 else 10.0))
    market_buyer_pts = 30.0 if inp.market_structure == "buyers_market" else (20.0 if inp.market_structure == "competitive" else (10.0 if inp.market_structure == "oligopoly" else 0.0))
    switch_buyer_pts = 25.0 if inp.switching_cost_level == "low" else (15.0 if inp.switching_cost_level == "medium" else (5.0 if inp.switching_cost_level == "high" else 0.0))
    batna_buyer_pts = 20.0 if inp.has_alternative_supplier else 0.0

    buyer_power = min(100.0, spend_pts + market_buyer_pts + switch_buyer_pts + batna_buyer_pts)

    # 2. Supplier Power Calculations (0 to 100)
    market_supp_pts = 40.0 if inp.market_structure == "monopoly" else (25.0 if inp.market_structure == "oligopoly" else (10.0 if inp.market_structure == "competitive" else 5.0))
    switch_supp_pts = 35.0 if inp.switching_cost_level == "prohibitive" else (25.0 if inp.switching_cost_level == "high" else (15.0 if inp.switching_cost_level == "medium" else 5.0))
    batna_supp_pts = 25.0 if not inp.has_alternative_supplier else 0.0

    supplier_power = min(100.0, market_supp_pts + switch_supp_pts + batna_supp_pts)

    # Net Leverage
    diff = buyer_power - supplier_power
    if diff > 15.0:
        net_leverage = "buyer_dominant"
        explanation = f"Buyer has strong leverage ({buyer_power:.0f} vs {supplier_power:.0f}). High market competition and switching flexibility."
    elif diff < -15.0:
        net_leverage = "supplier_dominant"
        explanation = f"Supplier has strong leverage ({supplier_power:.0f} vs {buyer_power:.0f}). Limited alternatives or high switching costs."
    else:
        net_leverage = "balanced"
        explanation = f"Balanced leverage ({buyer_power:.0f} vs {supplier_power:.0f}). Requires collaborative value-creation approach."

    # Kraljic Quadrant Matrix
    is_high_spend = contract_val >= 250_000
    is_high_risk = inp.switching_cost_level in ("high", "prohibitive") or inp.market_structure in ("monopoly", "oligopoly")

    if is_high_spend and is_high_risk:
        kraljic = "Strategic"
    elif is_high_spend and not is_high_risk:
        kraljic = "Leverage"
    elif not is_high_spend and is_high_risk:
        kraljic = "Bottleneck"
    else:
        kraljic = "Non-Critical"

    return LeverageAnalysis(
        buyer_power_score=round(buyer_power, 1),
        supplier_power_score=round(supplier_power, 1),
        net_leverage=net_leverage,
        kraljic_quadrant=kraljic,
        leverage_explanation=explanation,
    )


# ---------------------------------------------------------------------------
# Section 3 — BATNA Assessment Engine
# ---------------------------------------------------------------------------

def evaluate_batna(inp: NegotiationInput) -> BATNAAssessment:
    """
    Evaluate Best Alternative To a Negotiated Agreement (BATNA).
    """
    if not inp.has_alternative_supplier or inp.alternative_unit_price <= 0.0:
        return BATNAAssessment(
            batna_strength="None",
            batna_description="No immediate qualified alternative supplier available.",
            batna_value_usd=0.0,
        )

    alt_price = inp.alternative_unit_price
    quoted = inp.quoted_unit_price
    total_batna_val = round(alt_price * inp.annual_volume, 2)

    if alt_price < quoted:
        strength = "Strong"
        desc = f"Qualified alternative available at ${alt_price:.2f}/unit (lower than quoted ${quoted:.2f}/unit)."
    elif alt_price <= quoted * 1.05:
        strength = "Moderate"
        desc = f"Alternative available at ${alt_price:.2f}/unit (within 5% of quoted ${quoted:.2f}/unit)."
    else:
        strength = "Weak"
        desc = f"Alternative available but significantly higher priced (${alt_price:.2f}/unit vs quoted ${quoted:.2f}/unit)."

    return BATNAAssessment(
        batna_strength=strength,
        batna_description=desc,
        batna_value_usd=total_batna_val,
    )


# ---------------------------------------------------------------------------
# Section 4 — Target Pricing & Objectives Engine
# ---------------------------------------------------------------------------

def compute_target_pricing_and_objectives(
    inp: NegotiationInput,
    leverage: LeverageAnalysis,
    batna: BATNAAssessment,
) -> NegotiationObjectives:
    """
    Compute realistic target price, stretch target, walk-away ceiling, and non-price objectives.
    """
    quoted = inp.quoted_unit_price
    benchmark = inp.benchmark_unit_price if inp.benchmark_unit_price > 0 else quoted * 0.92

    if leverage.net_leverage == "buyer_dominant":
        target = min(benchmark, quoted * 0.90)
        stretch = min(benchmark * 0.95, quoted * 0.85)
        walk_away = batna.batna_value_usd / inp.annual_volume if (batna.batna_value_usd > 0 and batna.batna_strength in ("Strong", "Moderate")) else quoted * 0.97
    elif leverage.net_leverage == "balanced":
        target = min(benchmark, quoted * 0.94)
        stretch = min(benchmark * 0.90, quoted * 0.88)
        walk_away = max(benchmark, quoted * 0.98)
    else:  # supplier_dominant
        target = min(benchmark * 1.02, quoted * 0.97)
        stretch = min(benchmark, quoted * 0.94)
        walk_away = quoted * 1.02 if inp.switching_cost_level == "prohibitive" else quoted * 1.00

    target = round(target, 2)
    stretch = round(stretch, 2)
    walk_away = round(walk_away, 2)

    total_target_savings = round((quoted - target) * inp.annual_volume, 2)

    # Non-price objectives
    non_price = [
        f"Extend payment terms to Net {inp.target_payment_terms_days} days.",
        "Secure volume rebate tier (2% bonus rebate on annual spend > 120% target).",
        "Mandate quarterly supplier performance SLAs with delay penalties.",
        "Fix pricing for a minimum 24-month contract term.",
    ]

    return NegotiationObjectives(
        target_unit_price=target,
        stretch_target_price=stretch,
        walk_away_price=walk_away,
        total_target_savings_usd=max(0.0, total_target_savings),
        target_payment_terms_days=inp.target_payment_terms_days,
        non_price_objectives=non_price,
    )


# ---------------------------------------------------------------------------
# Section 5 — Concession Planning & Tactical Selection
# ---------------------------------------------------------------------------

def generate_concession_plan(leverage: LeverageAnalysis) -> list[ConcessionPlan]:
    """
    Generate structured Give-Get concession trade-offs.
    """
    if leverage.kraljic_quadrant == "Leverage":
        return [
            ConcessionPlan(
                give_item="Multi-Year Contract Commitment (2 Years)",
                get_item="5% Unit Price Reduction",
                concession_trigger="If supplier refuses initial target price of single-year contract",
                value_impact="Locks in volume and secures target savings",
            ),
            ConcessionPlan(
                give_item="Shorter Payment Terms (Net 30 instead of Net 60)",
                get_item="2% Early Payment Cash Discount",
                concession_trigger="If supplier cites working capital strain",
                value_impact="Net cost reduction via cash discount",
            ),
            ConcessionPlan(
                give_item="Exclusivity for regional category volume",
                get_item="Free freight DDP delivery terms",
                concession_trigger="Final closing concession",
                value_impact="Reduces logistics overhead",
            ),
        ]
    elif leverage.kraljic_quadrant == "Strategic":
        return [
            ConcessionPlan(
                give_item="Long-Term Joint Development Partnership (3 Years)",
                get_item="Open-Book Cost Breakdown & Index-Linked Pricing",
                concession_trigger="Initial strategic alignment meeting",
                value_impact="Transparent cost structure and joint efficiency gains",
            ),
            ConcessionPlan(
                give_item="Forecast Visibility & Demand Guarantee",
                get_item="Dedicated Production Line & SLA Guarantees",
                concession_trigger="Contract framing stage",
                value_impact="Ensures supply security and quality consistency",
            ),
        ]
    else:  # Bottleneck / Non-Critical
        return [
            ConcessionPlan(
                give_item="Vendor-Managed Inventory (VMI) Agreement",
                get_item="Guaranteed Lead Time Buffer (14 Days)",
                concession_trigger="Contract terms negotiation",
                value_impact="Mitigates stockout risk without inventory holding cost",
            ),
        ]


def select_negotiation_tactics(leverage: LeverageAnalysis) -> list[str]:
    """
    Select tactical negotiation strategies based on leverage and Kraljic quadrant.
    """
    if leverage.kraljic_quadrant == "Leverage":
        return [
            "Competitive Bidding / Reverse Auction Pressure",
            "Should-Cost Breakdown Audit",
            "Volume Bundling across Divisions",
            "Firm Walk-Away Signal at BATNA Ceiling",
        ]
    elif leverage.kraljic_quadrant == "Strategic":
        return [
            "Collaborative Value Engineering",
            "Index-Linked Raw Material Costing",
            "Executive-to-Executive Relationship Alignment",
            "Gain-Sharing / Continuous Improvement Rebates",
        ]
    elif leverage.kraljic_quadrant == "Bottleneck":
        return [
            "Risk Mitigation & Inventory Holding Incentives",
            "Standardization / Alternate Part Redesign Focus",
            "Long-Term Capacity Reservation",
        ]
    else:  # Non-Critical
        return [
            "Process Automation & E-Procurement Cataloging",
            "Standard Terms Standardization",
            "Low-Touch Administrative Streamlining",
        ]


def build_priority_matrix(inp: NegotiationInput) -> dict[str, str]:
    """
    Assign High / Medium / Low priority to negotiation terms.
    """
    return {
        "Unit Price Reduction": "High",
        "Payment Terms Extension": "High",
        "Lead Time & Delivery SLA": "Medium" if inp.delivery_score >= 80 else "High",
        "Quality Defect Guarantee": "Medium" if inp.quality_score >= 80 else "High",
        "Volume Rebate Structure": "Medium",
        "Contract Duration & Termination": "Low",
    }


# ---------------------------------------------------------------------------
# Section 6 — Public Strategy Engine Entry Points
# ---------------------------------------------------------------------------

def generate_negotiation_strategy(inp: NegotiationInput) -> NegotiationStrategyPlan:
    """
    Formulate a complete, data-driven negotiation strategy plan for a single supplier.
    """
    leverage = evaluate_leverage(inp)
    batna = evaluate_batna(inp)
    objectives = compute_target_pricing_and_objectives(inp, leverage, batna)
    tactics = select_negotiation_tactics(leverage)
    concessions = generate_concession_plan(leverage)
    priority_matrix = build_priority_matrix(inp)

    # Opening Move Determination
    if leverage.net_leverage == "buyer_dominant":
        opening_move = f"Open negotiation aggressively at stretch target price ${objectives.stretch_target_price:.2f}/unit. Emphasize competitive alternative offers."
    elif leverage.net_leverage == "balanced":
        opening_move = f"Open negotiation at benchmark target price ${objectives.target_unit_price:.2f}/unit. Focus on total cost structure and volume commitments."
    else:
        opening_move = f"Open negotiation collaboratively around pricing target ${objectives.target_unit_price:.2f}/unit. Emphasize long-term contract stability and demand predictability."

    return NegotiationStrategyPlan(
        supplier_id=inp.supplier_id,
        supplier_name=inp.supplier_name,
        leverage=leverage,
        batna=batna,
        objectives=objectives,
        primary_tactics=tactics,
        concession_plan=concessions,
        negotiation_priority_matrix=priority_matrix,
        recommended_opening_move=opening_move,
    )


def compare_negotiation_strategies(inputs: list[NegotiationInput]) -> NegotiationComparisonReport:
    """
    Generate and compare negotiation strategies for multiple suppliers.
    """
    plans = [generate_negotiation_strategy(inp) for inp in inputs]

    summary_table: list[dict[str, Any]] = []
    for plan in plans:
        summary_table.append({
            "supplier_id": plan.supplier_id,
            "supplier_name": plan.supplier_name,
            "kraljic_quadrant": plan.leverage.kraljic_quadrant,
            "net_leverage": plan.leverage.net_leverage,
            "target_unit_price": plan.objectives.target_unit_price,
            "stretch_target_price": plan.objectives.stretch_target_price,
            "walk_away_price": plan.objectives.walk_away_price,
            "target_savings_usd": plan.objectives.total_target_savings_usd,
            "batna_strength": plan.batna.batna_strength,
        })

    return NegotiationComparisonReport(
        strategies=plans,
        summary_table=summary_table,
    )
