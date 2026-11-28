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
    rfq_compliance_tier: str = "Qualified"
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
    projected_savings_usd: float
    executive_summary_text: str
    approval_level_required: str
    action_items: list[str]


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
                    "rfq_compliance_tier": s.rfq_compliance_tier,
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
    if s.rfq_compliance_tier == "Rejected" or s.overall_risk_rating == "Critical" or s.scorecard_score < 40.0:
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


def synthesize_recommendation(
    metadata: ReportMetadata,
    suppliers: list[ConsolidatedSupplierSummary],
) -> FinalProcurementRecommendation:
    """
    Synthesize consolidated supplier data into an executive award recommendation.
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

    # Sort suppliers by overall composite synthesis score
    # Synthesis score = 35% Scorecard + 35% RFQ Score (converted) + 30% (100 - Risk)
    def synthesis_score(sup: ConsolidatedSupplierSummary) -> float:
        if sup.procurement_decision == "Disqualified":
            return -100.0
        risk_comp = 100.0 - sup.overall_risk_score
        rfq_comp = 100.0 if sup.rfq_compliance_tier == "Qualified" else (70.0 if sup.rfq_compliance_tier == "Conditionally Qualified" else 40.0)
        return (sup.scorecard_score * 0.35) + (rfq_comp * 0.35) + (risk_comp * 0.30)

    suppliers.sort(key=synthesis_score, reverse=True)

    # Update decision tags
    for rank, sup in enumerate(suppliers):
        decision, approval = evaluate_supplier_decision(sup)
        if rank == 0 and decision != "Disqualified":
            sup.procurement_decision = "Award Winner"
        elif rank == 1 and decision != "Disqualified":
            sup.procurement_decision = "Secondary Backup"
        else:
            sup.procurement_decision = decision
        sup.approval_route = approval

    winner = suppliers[0]
    has_backup = len(suppliers) > 1 and suppliers[1].procurement_decision != "Disqualified"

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
    elif winner.procurement_decision == "Conditional Award":
        award_type = "Conditional Award"
        winner_name = winner.supplier_name
        winner_id = winner.supplier_id
        alloc_primary = 100.0
        alloc_secondary = 0.0
        summary_text = f"Recommend conditional award to {winner.supplier_name} pending execution of a formal Corrective Action Plan (CAP) and pricing finalization."
    else:
        award_type = "Sole Supplier Award"
        winner_name = winner.supplier_name
        winner_id = winner.supplier_id
        alloc_primary = 100.0
        alloc_secondary = 0.0
        summary_text = f"Recommend sole supplier award to {winner.supplier_name} based on top scorecard rating ({winner.scorecard_score:.1f}/100), full RFQ compliance, and manageable risk profile."

    contract_val = winner.rfq_total_cost
    savings = max(0.0, (winner.rfq_unit_price - winner.negotiation_target_price) * 1000.0)  # Estimated savings baseline

    action_items = [
        f"Initiate contract negotiations with {winner_name} at target price ${winner.negotiation_target_price:.2f}/unit.",
        f"Obtain formal {winner.approval_route}.",
        "Finalize Master Services Agreement (MSA) and Service Level Agreement (SLA) terms.",
    ]
    if has_backup and award_type == "Primary & Secondary Split Award":
        action_items.append(f"Execute secondary backup allocation agreement (20% volume) with {suppliers[1].supplier_name}.")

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
    lines.append(f"### Sourcing Decision")
    lines.append(f"> **{recommendation.award_type}**  ")
    lines.append(f"> {recommendation.executive_summary_text}")
    lines.append("")
    lines.append("| Decision Parameter | Value |")
    lines.append("| :--- | :--- |")
    lines.append(f"| **Primary Winner** | {recommendation.recommended_winner_name} ({recommendation.primary_award_allocation_pct:.0f}% Allocation) |")
    lines.append(f"| **Total Contract Value** | ${recommendation.contract_value_usd:,.2f} USD |")
    lines.append(f"| **Projected Savings Target** | ${recommendation.projected_savings_usd:,.2f} USD |")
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
        lines.append(f"* **Scorecard Performance**: {s.scorecard_score:.1f} / 100 ({s.scorecard_label})")
        lines.append(f"* **RFQ Commercial Offer**: ${s.rfq_unit_price:.2f}/unit (Lead Time: {s.rfq_lead_time_days} days) — Status: `{s.rfq_compliance_tier}`")
        lines.append(f"* **Risk Assessment**: Overall Score {s.overall_risk_score:.0f}/100 (`{s.overall_risk_rating}`) | Max Severity: `{s.max_risk_severity}`")
        lines.append(f"* **Negotiation Target**: Target ${s.negotiation_target_price:.2f} | Walk-Away ${s.negotiation_walk_away:.2f} | Position: `{s.net_leverage}` ({s.kraljic_quadrant})")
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
