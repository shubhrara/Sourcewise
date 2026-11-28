"""
export_report.py

Script for generating and exporting the final procurement recommendation report.
Part of the procurement_report_skill workflow.
Re-exports report generation functions from report_generator.py for backward compatibility.
"""

from skills.procurement_report_skill.scripts.report_generator import (
    ReportMetadata,
    ConsolidatedSupplierSummary,
    FinalProcurementRecommendation,
    ComprehensiveProcurementReport,
    generate_procurement_report,
    synthesize_recommendation,
    evaluate_supplier_decision,
)

__all__ = [
    "ReportMetadata",
    "ConsolidatedSupplierSummary",
    "FinalProcurementRecommendation",
    "ComprehensiveProcurementReport",
    "generate_procurement_report",
    "synthesize_recommendation",
    "evaluate_supplier_decision",
]
