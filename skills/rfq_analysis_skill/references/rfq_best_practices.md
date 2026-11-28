# RFQ Analysis & Proposal Evaluation Best Practices

This document serves as a reference guide for procurement analysts and automated evaluation engines when analyzing Request for Quotation (RFQ) documents and supplier proposal responses.

---

## 1. Structuring an RFQ & Essential Metadata

A well-structured RFQ ensures unambiguous proposal submissions and streamlines automated parsing and evaluation.

### Mandatory Metadata Fields
* **RFQ Identifier (`rfq_id`):** Unique tracking reference.
* **Buyer Entity & Category (`title`, `buyer_name`):** Legal purchasing entity and procurement commodity classification.
* **Commercial Baseline:** Target unit price, total budget, required quantity, and currency.
* **Delivery Baseline:** Target lead time (in calendar days), required Incoterms (e.g., DDP, FOB), and delivery location.
* **Payment Terms Target:** Standard credit terms (e.g., Net 60 days).
* **Technical Baseline:** Mandatory quality certifications (e.g., ISO 9001, IATF 16949) and exact technical specifications.

---

## 2. Mandatory Field Validation & Completeness Scoring

Before evaluating commercial or technical competitiveness, a proposal must undergo a completeness audit to verify all mandatory fields are present.

### Completeness Scoring Formula
$$\text{Completeness } \% = \left( \frac{\text{Number of Present Mandatory Fields}}{\text{Total Mandatory Fields}} \right) \times 100$$

### Critical Fields
1. Unit Price (`unit_price`)
2. Lead Time (`lead_time_days`)
3. Incoterms (`incoterms`)
4. Payment Terms (`payment_terms_days`)
5. Minimum Order Quantity (`moq`)
6. Currency (`currency`)

> **Rule:** If any mandatory field is missing, the proposal cannot be awarded a "Qualified" status until clarified or resubmitted.

---

## 3. Commercial Evaluation Methodology

Commercial evaluation assesses unit prices, Total Cost of Ownership (TCO), payment terms, and volume pricing structures against baseline expectations.

### A. Price Variance %
$$\text{Price Variance } \% = \left( \frac{\text{Quoted Unit Price} - \text{Target Unit Price}}{\text{Target Unit Price}} \right) \times 100$$

* **Negative Variance ($< 0\%$):** Indicates cost savings relative to target.
* **Positive Variance ($> 0\%$):** Indicates a premium above target.

### B. Payment Term Scoring
Credit terms directly affect working capital and cash flow:
* **Net 60 (Target):** Baseline score = 100.
* **Net 90 (+30 days):** Bonus awarded (+0.5 pts/day above target).
* **Net 30 (-30 days):** Penalty applied (-1.5 pts/day below target).

### C. Total Cost of Ownership (TCO) Consideration
Beyond unit price, commercial evaluations must factor in:
* **Incoterms Impact:** Freight and customs duties incurred under FOB vs DDP terms.
* **MOQ Impact:** Inventory holding costs if supplier MOQ exceeds required lot size.
* **Payment Term Financing Cost:** Cost of capital for shorter payment windows.

---

## 4. Technical & Quality Compliance Assessment

Technical compliance measures how accurately a supplier proposal meets technical specifications and quality certification standards.

### Certification Compliance
$$\text{Cert Compliance } \% = \left( \frac{\text{Certifications Met}}{\text{Required Certifications}} \right) \times 100$$

* Mandatory certifications (e.g., ISO 9001, RoHS, REACH) are treated as binary pass/fail gates.
* Non-conformance in mandatory certifications flags a quote as **Non-Compliant**.

---

## 5. Delivery & Lead Time Evaluation

Delivery evaluation assesses the supplier's quoted lead time against the buyer's required project milestone schedule.

### Lead Time Variance
$$\text{Lead Time Variance (Days)} = \text{Quoted Lead Time} - \text{Target Lead Time}$$

* Quoted lead times shorter than target earn schedule reliability bonuses.
* Quoted lead times exceeding target incur penalties (-3 points per delayed day).

---

## 6. Ambiguity & Risk Detection in Quotes

Unclear terms in supplier proposals represent commercial and legal risks. Automated parser rules flag the following ambiguities:

| Risk Signal | Ambiguity Condition | Impact / Mitigation |
| :--- | :--- | :--- |
| **Currency Mismatch** | Quote currency differs from RFQ requirement | Subject to FX fluctuation; requires conversion alignment |
| **Short Validity Period** | Proposal validity $< 30$ days | Risk of price expiration before internal approval |
| **Unstandardized Incoterms** | Non-standard Incoterms provided (e.g., "Freight Collect") | Ambiguous transfer of risk/cost; clarify before award |
| **Unstructured Pricing** | Variable or non-fixed pricing mechanisms | Uncapped financial exposure; negotiate fixed rate |
| **MOQ Exceedance** | MOQ $> 100\%$ of required volume | Excess inventory holding costs or scrap risk |

---

## 7. Recommendation Framework & Award Readiness

Suppliers are categorized into four deterministic tiers based on their evaluation scores and compliance flags:

1. **Qualified:** Score $\ge 75$, 100% mandatory fields present, no technical non-conformance, and price variance within acceptable limits ($\le 15\%$). Ready for contract award.
2. **Conditionally Qualified:** Score $\ge 60$. Meets core technical needs but contains ambiguities or price premiums requiring negotiation prior to award.
3. **Non-Compliant:** Missing mandatory certifications or failed technical requirements. Requires resubmission or formal exception approval.
4. **Rejected:** Score $< 40$ or missing critical mandatory fields (e.g., pricing absent). Disqualified from award consideration.
