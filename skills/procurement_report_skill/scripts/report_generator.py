"""
report_generator.py

Deterministic report generator for the procurement_report_skill.
Consolidates outputs from all specialist procurement skills:
  - Supplier Profile Skill (capabilities, background)
  - Supplier Scoring Skill (scorecards, benchmark variance)
  - RFQ Analysis Skill (commercial terms, technical specs, compliance)
  - Risk Assessment Skill (10-dimension risk matrix, severity ratings)
  - Negotiation Strategy Skill (target pricing, BATNA, concession plans)

Produces structured dataclasses, executive decision synthesis, approval routing,
action checklists, and publication-ready Markdown reports.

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
class ReportMetadata:
    """
    Metadata for the procurement report.
    """
    report_id: str
    title: str
    category: str
    author: str = "SourceWise AI Procurement Analyst"
    created_date: str = "2026-07-04"
    version: str = "1.0"


@dataclass
class ConsolidatedSupplierSummary:
    """
    Consolidated evaluation metrics for a single supplier synthesized from all skills.
    """
    supplier_id: str
    supplier_name: str
    country: str = "Unknown"
    years_in_business: int = 5
    annual_revenue_usd: float = 10_000_000.0
    credit_rating: str = "NR"
    scorecard_score: float = 75.0           # From supplier_scoring_skill
    scorecard_label: str = "Acceptable"
    rfq_unit_price: float = 0.0             # From rfq_analysis_skill
    rfq_total_cost: float = 0.0
    rfq_lead_time_days: int = 0
    # Deliberately not "Qualified": an omitted tier is unknown evidence, and
    # the report must not claim compliance nobody supplied.
    rfq_compliance_tier: str = "Not Evaluated"
    # Evidence behind the tier, copied from the RFQ evaluation when available.
    rfq_price_variance_pct: float | None = None
    rfq_lead_time_variance_days: int | None = None
    rfq_flags: dict[str, bool] = field(default_factory=dict)
    rfq_target_unit_price: float | None = None
    rfq_target_lead_time_days: int | None = None
    rfq_compliance_basis: str = "caller_supplied"
    rfq_breaches: list[str] = field(default_factory=list)
    scorecard_rank: int = 0
    synthesis_score: float = 0.0
    overall_risk_score: float = 30.0        # From risk_assessment_skill
    overall_risk_rating: str = "Medium"
    max_risk_severity: str = "Medium"
    negotiation_target_price: float = 0.0   # From negotiation_strategy_skill
    negotiation_walk_away: float = 0.0
    net_leverage: str = "balanced"
    kraljic_quadrant: str = "Leverage"
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    procurement_decision: Literal["Award Winner", "Secondary Backup", "Conditional Award", "Disqualified"] = "Conditional Award"
    approval_route: str = "Procurement Manager Approval"


@dataclass
class FinalProcurementRecommendation:
    """
    Executive decision synthesis and award recommendation.
    """
    recommended_winner_name: str
    recommended_winner_id: str
    award_type: Literal["Sole Supplier Award", "Primary & Secondary Split Award", "Conditional Award", "Re-Bid Required"]
    primary_award_allocation_pct: float     # e.g., 80.0%
    secondary_award_allocation_pct: float   # e.g., 20.0%
    contract_value_usd: float
    # None when the supplier data is not enough to work it out.
    projected_savings_usd: float | None
    executive_summary_text: str
    approval_level_required: str
    action_items: list[str]
    scorecard_leader_name: str = ""
    compliance_disclosures: list[str] = field(default_factory=list)


@dataclass
class ComprehensiveProcurementReport:
    """
    Final, consolidated procurement report containing all structured summaries and generated Markdown text.
    """
    metadata: ReportMetadata
    recommendation: FinalProcurementRecommendation
    suppliers: list[ConsolidatedSupplierSummary]
    markdown_content: str

    def to_dict(self) -> dict[str, Any]:
        """
        Convert report to dictionary for backward compatibility.
        """
        return {
            "metadata": {
                "report_id": self.metadata.report_id,
                "title": self.metadata.title,
                "category": self.metadata.category,
                "author": self.metadata.author,
                "created_date": self.metadata.created_date,
                "version": self.metadata.version,
            },
            "recommendation": {
                "recommended_winner_name": self.recommendation.recommended_winner_name,
                "recommended_winner_id": self.recommendation.recommended_winner_id,
                "award_type": self.recommendation.award_type,
                "primary_award_allocation_pct": self.recommendation.primary_award_allocation_pct,
                "secondary_award_allocation_pct": self.recommendation.secondary_award_allocation_pct,
                "contract_value_usd": self.recommendation.contract_value_usd,
                "projected_savings_usd": self.recommendation.projected_savings_usd,
                "executive_summary_text": self.recommendation.executive_summary_text,
                "approval_level_required": self.recommendation.approval_level_required,
                "action_items": self.recommendation.action_items,
                "scorecard_leader_name": self.recommendation.scorecard_leader_name,
                "compliance_disclosures": self.recommendation.compliance_disclosures,
            },
            "suppliers": [
                {
                    "supplier_id": s.supplier_id,
                    "supplier_name": s.supplier_name,
                    "country": s.country,
                    "scorecard_score": s.scorecard_score,
                    "scorecard_label": s.scorecard_label,
                    "rfq_unit_price": s.rfq_unit_price,
                    "rfq_total_cost": s.rfq_total_cost,
                    "rfq_lead_time_days": s.rfq_lead_time_days,
                    "rfq_compliance_tier": s.rfq_compliance_tier,
                    "rfq_compliance_basis": s.rfq_compliance_basis,
                    "rfq_breaches": s.rfq_breaches,
                    "scorecard_rank": s.scorecard_rank,
                    "synthesis_score": s.synthesis_score,
                    "overall_risk_score": s.overall_risk_score,
                    "overall_risk_rating": s.overall_risk_rating,
                    "negotiation_target_price": s.negotiation_target_price,
                    "negotiation_walk_away": s.negotiation_walk_away,
                    "net_leverage": s.net_leverage,
                    "procurement_decision": s.procurement_decision,
                    "approval_route": s.approval_route,
                    "strengths": s.strengths,
                    "weaknesses": s.weaknesses,
                }
                for s in self.suppliers
            ],
            "markdown_content": self.markdown_content,
        }


# ---------------------------------------------------------------------------
# Section 2 — Procurement Decision & Synthesis Engine
# ---------------------------------------------------------------------------

def evaluate_supplier_decision(s: ConsolidatedSupplierSummary) -> tuple[str, str]:
    """
    Determine procurement decision and approval routing for an individual supplier.
    """
    # A non-compliant or rejected RFQ response is not awardable, conditionally
    # or otherwise. Treating only "Rejected" as disqualifying let a quote with
    # missing mandatory certifications be tagged "Conditional Award".
    if (
        s.rfq_compliance_tier in ("Rejected", "Non-Compliant")
        or s.overall_risk_rating == "Critical"
        or s.scorecard_score < 40.0
    ):
        decision = "Disqualified"
    elif s.scorecard_score >= 80.0 and s.overall_risk_score < 40.0 and s.rfq_compliance_tier == "Qualified":
        decision = "Award Winner"
    elif s.scorecard_score >= 70.0 and s.overall_risk_score < 50.0:
        decision = "Secondary Backup"
    else:
        decision = "Conditional Award"

    # Approval routing matrix
    if s.rfq_total_cost >= 1_000_000.0 or s.overall_risk_rating in ("High", "Critical"):
        approval = "Executive Committee / CPO Approval Required"
    elif s.rfq_total_cost >= 250_000.0:
        approval = "Procurement Director Approval Required"
    else:
        approval = "Procurement Manager Approval Required"

    return decision, approval


# The RFQ evaluation's own breach flags. Price and delivery targets are
# evaluation preferences in the RFQ contract (the mandatory requirements are
# separate fields and certifications), so a breach does not disqualify a
# supplier, but it must be disclosed and it makes any award conditional.
def _rfq_breaches(s: ConsolidatedSupplierSummary) -> list[str]:
    """Return the human-readable RFQ variances that were actually evidenced."""
    flags = s.rfq_flags or {}
    breaches: list[str] = []

    price_over = flags.get("price_exceeds_target") or (
        s.rfq_price_variance_pct is not None and s.rfq_price_variance_pct > 0
    )
    if price_over:
        if s.rfq_price_variance_pct is not None:
            target = (
                f" against the ${s.rfq_target_unit_price:.2f} target"
                if s.rfq_target_unit_price is not None
                else " against the RFQ price target"
            )
            breaches.append(
                f"unit price ${s.rfq_unit_price:.2f} is "
                f"{s.rfq_price_variance_pct:+.2f}%{target}"
            )
        else:
            breaches.append(f"unit price ${s.rfq_unit_price:.2f} exceeds the RFQ target")

    lead_over = flags.get("lead_time_exceeds_target") or (
        s.rfq_lead_time_variance_days is not None and s.rfq_lead_time_variance_days > 0
    )
    if lead_over:
        if s.rfq_lead_time_variance_days is not None:
            target = (
                f" against the {s.rfq_target_lead_time_days}-day target"
                if s.rfq_target_lead_time_days is not None
                else " against the RFQ lead-time target"
            )
            breaches.append(
                f"quoted lead time {s.rfq_lead_time_days} days is "
                f"+{s.rfq_lead_time_variance_days} days{target}"
            )
        else:
            breaches.append(
                f"quoted lead time {s.rfq_lead_time_days} days exceeds the RFQ target"
            )

    if flags.get("moq_exceeds_requirement"):
        breaches.append("quoted MOQ exceeds the required batch size")
    if flags.get("missing_certifications"):
        breaches.append("required certifications are missing")
    if flags.get("missing_mandatory_fields"):
        breaches.append("mandatory quote fields are missing")
    return breaches


def _tier_component(tier: str) -> float:
    """The existing RFQ component of the synthesis formula (unchanged)."""
    return 100.0 if tier == "Qualified" else (
        70.0 if tier in ("Conditionally Qualified", "Conditional") else 40.0
    )


def _composite_score(sup: ConsolidatedSupplierSummary) -> float:
    """35% scorecard + 35% RFQ compliance + 30% (100 - risk). Unchanged."""
    if sup.procurement_decision == "Disqualified":
        return -100.0
    return (
        (sup.scorecard_score * 0.35)
        + (_tier_component(sup.rfq_compliance_tier) * 0.35)
        + ((100.0 - sup.overall_risk_score) * 0.30)
    )


def _projected_savings(winner: ConsolidatedSupplierSummary) -> float | None:
    """Money saved on the whole order if the target price is reached.

    The number of units is the quoted total divided by the quoted unit price.
    """
    unit_price = winner.rfq_unit_price
    target = winner.negotiation_target_price
    if unit_price <= 0 or winner.rfq_total_cost <= 0 or target <= 0:
        return None
    units = winner.rfq_total_cost / unit_price
    return round(max(0.0, unit_price - target) * units, 2)


def synthesize_recommendation(
    metadata: ReportMetadata,
    suppliers: list[ConsolidatedSupplierSummary],
) -> FinalProcurementRecommendation:
    """
    Synthesize consolidated supplier data into an executive award recommendation.

    The synthesis weights are unchanged. What changed is the evidence behind
    them: the RFQ component uses the tier produced by the RFQ evaluation (or
    the caller's tier when no evaluation is attached), every breach is
    disclosed, and scorecard ranks are computed rather than asserted.
    """
    if not suppliers:
        return FinalProcurementRecommendation(
            recommended_winner_name="None",
            recommended_winner_id="N/A",
            award_type="Re-Bid Required",
            primary_award_allocation_pct=0.0,
            secondary_award_allocation_pct=0.0,
            contract_value_usd=0.0,
            projected_savings_usd=0.0,
            executive_summary_text="No suppliers evaluated. Re-bidding is required.",
            approval_level_required="Procurement Manager Approval Required",
            action_items=["Issue new RFQ to expanded supplier database."],
        )

    # Record every supplier's evidence-backed status and ranks before sorting.
    for sup in suppliers:
        sup.rfq_breaches = _rfq_breaches(sup)
        # 1 + the number of suppliers with a strictly higher scorecard score,
        # so a genuine leader can be distinguished from a lower-ranked winner.
        sup.scorecard_rank = 1 + sum(
            1 for other in suppliers if other.scorecard_score > sup.scorecard_score
        )
        sup.synthesis_score = round(_composite_score(sup), 3)

    # Synthesis score = 35% Scorecard + 35% RFQ Score (converted) + 30% (100 - Risk)
    # A supplier that may not be awarded goes last, whatever its score. Otherwise a
    # disqualified supplier in first place hid valid ones and forced a re-bid.
    suppliers.sort(
        key=lambda sup: (
            evaluate_supplier_decision(sup)[0] != "Disqualified",
            sup.synthesis_score,
        ),
        reverse=True,
    )

    # Update decision tags. A caller-supplied disqualification is preserved;
    # otherwise the decision is recomputed from the RFQ tier and risk.
    for rank, sup in enumerate(suppliers):
        decision, approval = evaluate_supplier_decision(sup)
        if sup.procurement_decision == "Disqualified":
            decision = "Disqualified"
        if rank == 0 and decision != "Disqualified":
            sup.procurement_decision = "Award Winner"
        elif rank == 1 and decision != "Disqualified":
            sup.procurement_decision = "Secondary Backup"
        else:
            sup.procurement_decision = decision
        sup.approval_route = approval

    winner = suppliers[0]
    has_backup = len(suppliers) > 1 and suppliers[1].procurement_decision != "Disqualified"
    scorecard_leader = max(suppliers, key=lambda sup: sup.scorecard_score)
    winner_is_scorecard_leader = winner.scorecard_rank == 1
    winner_has_breaches = bool(winner.rfq_breaches)
    winner_is_qualified = winner.rfq_compliance_tier == "Qualified"

    if winner.procurement_decision == "Disqualified":
        award_type = "Re-Bid Required"
        winner_name = "None"
        winner_id = "N/A"
        alloc_primary = 0.0
        alloc_secondary = 0.0
        summary_text = "All submitted proposals were disqualified due to critical risk or technical non-compliance. Re-bidding is recommended."
    elif has_backup and winner.overall_risk_score >= 40.0:
        award_type = "Primary & Secondary Split Award"
        winner_name = winner.supplier_name
        winner_id = winner.supplier_id
        alloc_primary = 80.0
        alloc_secondary = 20.0
        summary_text = f"Recommend split award to {winner.supplier_name} (80% primary volume) and {suppliers[1].supplier_name} (20% secondary backup volume) to mitigate supply risk."
    elif winner_has_breaches or not winner_is_qualified:
        award_type = "Conditional Award"
        winner_name = winner.supplier_name
        winner_id = winner.supplier_id
        alloc_primary = 100.0
        alloc_secondary = 0.0
        summary_text = (
            f"Recommend conditional award to {winner.supplier_name}. "
            "The award is conditional on closing the disclosed RFQ variances "
            "and finalising pricing."
        )
    else:
        award_type = "Sole Supplier Award"
        winner_name = winner.supplier_name
        winner_id = winner.supplier_id
        alloc_primary = 100.0
        alloc_secondary = 0.0
        summary_text = f"Recommend sole supplier award to {winner.supplier_name}."

    # State the ranking evidence instead of asserting a superlative. The claim
    # "top scorecard rating" is only true for rank 1.
    disqualified = [s for s in suppliers if s.procurement_decision == "Disqualified"]
    eligible = len(suppliers) - len(disqualified)
    ranked_among = (
        f"{eligible} eligible suppliers"
        if disqualified and eligible
        else f"{len(suppliers)}"
    )
    ranking_text = (
        f"Composite award score {winner.synthesis_score:.2f}/100 ranks it 1 of "
        f"{ranked_among} (35% scorecard, 35% RFQ compliance, 30% risk). "
    )
    if winner_is_scorecard_leader:
        ranking_text += (
            f"It is also the scorecard leader at {winner.scorecard_score:.1f}/100."
        )
    else:
        reasons: list[str] = []
        if scorecard_leader.procurement_decision == "Disqualified":
            reasons.append(f"the disqualification of {scorecard_leader.supplier_name}")
        if winner.overall_risk_score < scorecard_leader.overall_risk_score:
            reasons.append(
                f"its lower assessed risk ({winner.overall_risk_score:.1f} vs "
                f"{scorecard_leader.overall_risk_score:.1f})"
            )
        if _tier_component(winner.rfq_compliance_tier) > _tier_component(
            scorecard_leader.rfq_compliance_tier
        ):
            reasons.append(
                "its stronger RFQ compliance status "
                f"({winner.rfq_compliance_tier} vs {scorecard_leader.rfq_compliance_tier})"
            )
        if not reasons:
            reasons.append("the combined scorecard, compliance and risk weighting")
        ranking_text += (
            f"It is scorecard rank {winner.scorecard_rank} of {len(suppliers)} at "
            f"{winner.scorecard_score:.1f}/100; {scorecard_leader.supplier_name} "
            f"has the higher scorecard ({scorecard_leader.scorecard_score:.1f}). "
            f"The composite ranks {winner.supplier_name} first because of "
            f"{'; '.join(reasons)}."
        )

    if winner_has_breaches:
        ranking_text += (
            " Disclosed RFQ variances: "
            + "; ".join(winner.rfq_breaches)
            + ". Price and delivery targets are evaluation preferences in this "
            "RFQ, not mandatory constraints, so the award remains conditional "
            "rather than compliant."
        )
    elif not winner_is_qualified:
        ranking_text += (
            f" RFQ compliance is '{winner.rfq_compliance_tier}' "
            f"({winner.rfq_compliance_basis}); no full-compliance claim is made."
        )

    summary_text = f"{summary_text} {ranking_text}"

    contract_val = winner.rfq_total_cost
    savings = _projected_savings(winner)

    action_items = [
        f"Initiate contract negotiations with {winner_name} at target price ${winner.negotiation_target_price:.2f}/unit.",
        f"Obtain formal {winner.approval_route}.",
        "Finalize Master Services Agreement (MSA) and Service Level Agreement (SLA) terms.",
    ]
    if has_backup and award_type == "Primary & Secondary Split Award":
        action_items.append(f"Execute secondary backup allocation agreement (20% volume) with {suppliers[1].supplier_name}.")
    if winner_has_breaches:
        action_items.append(
            "Obtain written commercial approval for the disclosed RFQ variances "
            "or renegotiate them to target before signature."
        )

    return FinalProcurementRecommendation(
        recommended_winner_name=winner_name,
        recommended_winner_id=winner_id,
        award_type=award_type,
        primary_award_allocation_pct=alloc_primary,
        secondary_award_allocation_pct=alloc_secondary,
        contract_value_usd=contract_val,
        projected_savings_usd=savings,
        executive_summary_text=summary_text,
        approval_level_required=winner.approval_route,
        action_items=action_items,
        scorecard_leader_name=scorecard_leader.supplier_name,
        compliance_disclosures=list(winner.rfq_breaches),
    )


# ---------------------------------------------------------------------------
# Section 3 — Publication-Ready Markdown Report Generator
# ---------------------------------------------------------------------------

def generate_markdown_report(
    metadata: ReportMetadata,
    recommendation: FinalProcurementRecommendation,
    suppliers: list[ConsolidatedSupplierSummary],
) -> str:
    """
    Generate professional, publication-ready GitHub-Flavored Markdown text for the procurement report.
    """
    lines: list[str] = []

    # Title & Metadata
    lines.append(f"# Executive Procurement Recommendation Report: {metadata.title}")
    lines.append("")
    lines.append(f"> **Report Reference ID**: `{metadata.report_id}`  ")
    lines.append(f"> **Procurement Category**: {metadata.category}  ")
    lines.append(f"> **Author**: {metadata.author}  ")
    lines.append(f"> **Date**: {metadata.created_date} | **Version**: {metadata.version}  ")
    lines.append(f"> **Recommended Awardee**: **{recommendation.recommended_winner_name}** ({recommendation.award_type})  ")
    lines.append(f"> **Approval Required**: **{recommendation.approval_level_required}**")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. Executive Summary
    lines.append("## 1. Executive Summary & Sourcing Decision")
    lines.append("")
    lines.append("### Sourcing Decision")
    lines.append(f"> **{recommendation.award_type}**  ")
    lines.append(f"> {recommendation.executive_summary_text}")
    lines.append("")
    savings = recommendation.projected_savings_usd
    savings_text = "Not available" if savings is None else f"${savings:,.2f} USD"
    lines.append("| Decision Parameter | Value |")
    lines.append("| :--- | :--- |")
    lines.append(f"| **Primary Winner** | {recommendation.recommended_winner_name} ({recommendation.primary_award_allocation_pct:.0f}% Allocation) |")
    lines.append(f"| **Total Contract Value** | ${recommendation.contract_value_usd:,.2f} USD |")
    lines.append(f"| **Projected Savings Target** | {savings_text} |")
    lines.append(f"| **Required Approval Level** | {recommendation.approval_level_required} |")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 2. Consolidated Supplier Comparison Matrix
    lines.append("## 2. Consolidated Supplier Evaluation Matrix")
    lines.append("")
    lines.append("The table below consolidates outputs from the Supplier Scorecard, RFQ Analysis, Risk Assessment, and Negotiation Strategy skills.")
    lines.append("")
    lines.append("| Rank / Decision | Supplier Name | Scorecard Score | Quoted Price | Target Price | RFQ Tier | Risk Rating | Net Leverage | Decision |")
    lines.append("| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")

    for rank, s in enumerate(suppliers, start=1):
        lines.append(
            f"| **{rank}** | **{s.supplier_name}** | {s.scorecard_score:.1f} ({s.scorecard_label}) | "
            f"${s.rfq_unit_price:.2f} | ${s.negotiation_target_price:.2f} | {s.rfq_compliance_tier} | "
            f"{s.overall_risk_rating} ({s.overall_risk_score:.0f}) | {s.net_leverage} | **{s.procurement_decision}** |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # 3. Detailed Supplier Profiles & Risk Analyses
    lines.append("## 3. Detailed Supplier Profiles & Risk Assessment")
    lines.append("")

    for s in suppliers:
        lines.append(f"### {s.supplier_name} (`{s.supplier_id}`)")
        lines.append("")
        lines.append(f"* **Country of Incorporation**: {s.country} ({s.years_in_business} years in business)")
        lines.append(f"* **Credit Rating & Financial Size**: Credit {s.credit_rating} | Revenue ${s.annual_revenue_usd / 1_000_000:.1f}M USD")
        lines.append(
            f"* **Scorecard Performance**: {s.scorecard_score:.1f} / 100 "
            f"({s.scorecard_label}) — Rank {s.scorecard_rank} of {len(suppliers)}"
        )
        lines.append(
            f"* **RFQ Commercial Offer**: ${s.rfq_unit_price:.2f}/unit "
            f"(Lead Time: {s.rfq_lead_time_days} days) — Status: "
            f"`{s.rfq_compliance_tier}` (basis: {s.rfq_compliance_basis})"
        )
        if s.rfq_breaches:
            lines.append(
                "* **Disclosed RFQ Variances**: " + "; ".join(s.rfq_breaches)
            )
        else:
            lines.append("* **Disclosed RFQ Variances**: None recorded.")
        lines.append(f"* **Risk Assessment**: Overall Score {s.overall_risk_score:.0f}/100 (`{s.overall_risk_rating}`) | Max Severity: `{s.max_risk_severity}`")
        lines.append(f"* **Negotiation Target**: Target ${s.negotiation_target_price:.2f} | Walk-Away ${s.negotiation_walk_away:.2f} | Position: `{s.net_leverage}` ({s.kraljic_quadrant})")
        lines.append(f"* **Composite Award Score**: {s.synthesis_score:.2f} / 100")
        lines.append("")
        lines.append("**Strengths:**")
        if s.strengths:
            for st in s.strengths:
                lines.append(f"* {st}")
        else:
            lines.append("* Standard capability across evaluated dimensions.")
        lines.append("")
        lines.append("**Weaknesses / Concerns:**")
        if s.weaknesses:
            for w in s.weaknesses:
                lines.append(f"* {w}")
        else:
            lines.append("* No critical weaknesses identified.")
        lines.append("")

    lines.append("---")
    lines.append("")

    # 4. Action Items & Approval Roadmap
    lines.append("## 4. Action Items & Implementation Roadmap")
    lines.append("")
    for idx, item in enumerate(recommendation.action_items, start=1):
        lines.append(f"- [ ] **Step {idx}:** {item}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*Report generated by SourceWise AI Procurement Analyst · procurement_report_skill · {metadata.created_date}*")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Section 4 — Public Entry Points
# ---------------------------------------------------------------------------

def generate_procurement_report(
    metadata: ReportMetadata,
    suppliers: list[ConsolidatedSupplierSummary],
) -> ComprehensiveProcurementReport:
    """
    Main entry point for generating a comprehensive, consolidated procurement recommendation report.
    """
    recommendation = synthesize_recommendation(metadata, suppliers)
    markdown_content = generate_markdown_report(metadata, recommendation, suppliers)

    return ComprehensiveProcurementReport(
        metadata=metadata,
        recommendation=recommendation,
        suppliers=suppliers,
        markdown_content=markdown_content,
    )
