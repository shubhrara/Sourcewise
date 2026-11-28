# Executive Procurement Reporting & Decision Framework

This document details the standards, decision engine rules, approval routing hierarchies, and consolidation methodologies used by the `procurement_report_skill` to compile final executive sourcing recommendations.

---

## 1. Multi-Skill Data Consolidation Methodology

The final procurement report synthesizes outputs from five specialized skills into a unified sourcing recommendation:

```
[Supplier Profile Skill]  --> Capability, Background, Financials, Certifications
[Supplier Scoring Skill]  --> Normalized Scores (0-100), Benchmarks, Strengths/Weaknesses
[RFQ Analysis Skill]     --> Commercial Pricing, TCO, Lead Time, RFQ Compliance Tier
[Risk Assessment Skill]  --> 10-Dimension Risk Score (0-100), Likelihood, Impact, Severity
[Negotiation Skill]      --> Target Price, Stretch Target, Walk-Away Price, Net Leverage
                                         │
                                         ▼
                     [procurement_report_skill Decision Engine]
                                         │
                                         ▼
                      [Executive Procurement Report & Award]
```

### Synthesis Score Formula
To rank suppliers objectively across disparate skill outputs, a **Synthesis Index ($I_{syn}$)** is computed:

$$I_{syn} = (S_{scorecard} \times 0.35) + (S_{rfq} \times 0.35) + ((100 - R_{risk}) \times 0.30)$$

Where:
* $S_{scorecard}$ = Composite score from `supplier_scoring_skill` ($0 - 100$)
* $S_{rfq}$ = RFQ compliance score ($100$ for Qualified, $70$ for Conditionally Qualified, $40$ for Non-Compliant)
* $R_{risk}$ = Overall risk score from `risk_assessment_skill` ($0 - 100$)

---

## 2. Supplier Award Decision Engine Logic

The decision engine assigns each evaluated supplier into one of four deterministic decision categories:

| Decision | Criteria | Sourcing Action |
| :--- | :--- | :--- |
| **Award Winner** | Highest $I_{syn}$ score, $S_{scorecard} \ge 80$, RFQ Qualified, $R_{risk} < 40$ | Award primary supply volume ($80\% - 100\%$). |
| **Secondary Backup** | Second highest $I_{syn}$ score, $S_{scorecard} \ge 70$, $R_{risk} < 50$ | Award backup allocation ($20\%$) or place on qualified secondary roster. |
| **Conditional Award** | Score $50 - 69.9$ or active non-critical risk flags | Award contingent upon executing a Corrective Action Plan (CAP). |
| **Disqualified** | RFQ Tier = "Rejected", $R_{risk} \ge 70$, or Score $< 40$ | Exclude from award consideration; log non-compliance rationale. |

---

## 3. Strategic Award Allocation Types

1. **Sole Supplier Award ($100\%$ Allocation):** Recommended when the winning supplier has low risk ($R_{risk} < 30$), superior scorecard rating ($\ge 85$), and competitive pricing.
2. **Primary & Secondary Split Award ($80\% / 20\%$ Split):** Recommended when total contract spend is high ($> \$500\text{k}$) or when the primary winner's risk is Moderate ($R_{risk} \ge 40$), ensuring business continuity via an active backup.
3. **Conditional Award:** Recommended when supplier is the sole viable candidate but requires pre-award pricing negotiations or quality remediation.
4. **Re-Bid Required:** Triggered when all evaluated suppliers are disqualified.

---

## 4. Governance & Approval Escalation Hierarchy

To maintain auditability and internal control, the report automatically assigns an approval routing based on contract value and risk rating:

| Total Contract Spend (USD) | Max Risk Severity | Required Approval Authority |
| :--- | :--- | :--- |
| $< \$250,000$ | Low / Medium | **Procurement Manager Approval** |
| $\$250,000 - \$1,000,000$ | Low / Medium | **Procurement Director Approval** |
| $> \$1,000,000$ OR | High / Critical | **Executive Procurement Committee / CPO Approval** |

---

## 5. Report Auditability & Quality Standards

Every recommendation report must satisfy the following principles:
* **Traceability:** All numbers, scores, and prices must match the outputs of underlying skills.
* **Completeness:** Must contain explicit executive recommendations, risk flags, negotiation targets, and actionable next steps.
* **No Speculation:** Unverified claims or missing data must be explicitly noted as missing/unverified rather than assumed.
