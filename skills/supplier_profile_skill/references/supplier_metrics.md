# Supplier Evaluation Metrics Reference

> **Scope**: This document is a knowledge reference for the `supplier_profile_skill`.
> It explains every evaluation metric used during supplier profiling and scoring.
> Numeric thresholds shown throughout this document correspond to the constants
> defined in `scripts/generate_profile.py` and can be tuned there without
> modifying agent logic.
> This document is not a prompt and contains no instructions for any agent or LLM.

---

## 1. Company Profile

### Definition
The Company Profile captures foundational identity attributes of a supplier: legal name,
incorporation country, regional presence, years in business, and primary ownership structure.

### Why It Matters
A supplier's corporate identity is the anchor for all downstream due diligence.
Misidentified or incomplete identity data leads to incorrect risk attribution,
duplicate supplier records, and compliance failures.

### Typical Evaluation Criteria
| Attribute | What to verify |
|---|---|
| Legal name | Matches trade registry; no aliases hiding sanctions exposure |
| Country of incorporation | Jurisdiction risk, trade agreement eligibility |
| Years in business | Longevity as a proxy for financial resilience |
| Ownership structure | Ultimate beneficial owner; subsidiary vs. parent risk |

### Example Interpretation
A supplier incorporated for fewer than 3 years in a high-risk jurisdiction with an
opaque ownership structure scores lower on corporate profile even if individual
performance metrics look acceptable.

---

## 2. Manufacturing Capability

### Definition
Manufacturing capability describes the breadth and depth of a supplier's production
processes, equipment, tooling, workforce skills, and technology stack.

### Why It Matters
A supplier with narrow or outdated manufacturing capability represents a single-point
failure for complex procurement categories.  Understanding capability prevents
over-reliance on suppliers who cannot flex to accommodate design changes or new product
introductions.

### Typical Evaluation Criteria
| Criterion | Description |
|---|---|
| Primary processes | Core manufacturing methods (e.g., injection moulding, CNC, casting) |
| Secondary processes | Supporting capabilities (e.g., surface treatment, assembly) |
| Equipment age | Age and maintenance status of critical machinery |
| Workforce skill level | Proportion of skilled to unskilled workers; training programmes |
| Technology adoption | ERP/MES systems, automation level, Industry 4.0 readiness |

### Example Interpretation
A supplier offering only manual assembly with no CNC capability is unsuitable for
precision-machined components.  A supplier with full in-house tooling, CMM inspection,
and AS9100-certified processes is rated highly capable for aerospace sub-components.

---

## 3. Production Capacity

### Definition
Production capacity quantifies the maximum output volume a supplier can sustain,
how much of that capacity is already committed, and how quickly they can respond
to demand fluctuations.

### Why It Matters
Insufficient capacity or high utilisation rates create supply disruptions when demand
spikes or when a peer customer of the supplier has a surge.  Buyers need a clear view
of available headroom and typical lead times.

### Typical Evaluation Criteria
| Metric | Target range |
|---|---|
| Monthly capacity (units) | Must exceed projected peak demand by ≥ 20 % |
| Current utilisation % | Comfortable ≤ 70 % (score 100); adequate ≤ 85 % (score 80); strained ≤ 95 % (score 50); critical > 95 % (score 20) |
| Standard lead time (days) | Category-dependent; typically ≤ 30 days for direct materials |
| Surge capacity | Ability to increase output by 25–30 % within 4 weeks |

### Example Interpretation
A supplier running at 92 % utilisation with a 45-day lead time is capacity-strained.
Even if their quality and delivery metrics are excellent, they represent a supply risk
for growth scenarios or emergency orders.

---

## 4. Certifications

### Definition
Certifications are third-party attestations that a supplier meets specific quality,
environmental, safety, or industry-standard requirements.

### Why It Matters
Certifications provide an objective, audited signal of a supplier's process maturity.
They are often contractually mandatory (e.g., ISO 9001 for automotive Tier 1 suppliers)
and can be a prerequisite for regulatory export licences.

### Common Certifications by Domain
| Domain | Certifications |
|---|---|
| Quality Management | ISO 9001, IATF 16949, AS9100, ISO 13485 |
| Environmental | ISO 14001, ISO 50001 |
| Information Security | ISO 27001, SOC 2 |
| Health & Safety | ISO 45001, OHSAS 18001 |
| Sustainability / Social | SA8000, B-Corp |
| Food Safety | FSSC 22000, BRC, SQF |

### Typical Evaluation Criteria
- Number of certifications held relative to category requirements
- Certification scope (full site vs. partial)
- Recency of last audit and certification renewal date
- Certifying body accreditation status

### Example Interpretation
A medical device component supplier with ISO 13485 and ISO 14001, last audited within
12 months, scores high.  A supplier whose ISO 9001 certificate expired 18 months ago
raises a significant red flag regardless of claimed quality performance.

---

## 5. Quality Performance

### Definition
Quality performance measures how reliably a supplier delivers conforming products.
Key indicators are defect rate, return rate, and the frequency of quality incidents.

### Why It Matters
Poor quality directly drives rework costs, production line stoppages, customer
complaints, and warranty claims.  Even a 1 % defect rate in high-volume procurement
represents thousands of non-conforming parts per month.

### Typical Evaluation Criteria
| Metric | Excellent | Acceptable | Poor |
|---|---|---|---|
| Defect rate % | < 0.5 % (base 100) | < 3.0 % (base 60) | ≥ 5.0 % (base 20) |
| Return rate % | < 2.0 % (no penalty) | — | ≥ 2.0 % (−10 pts) |
| Quality incidents (12 m) | 0 | 1–2 (−5 pts each) | ≥ 4 (−20 pts cap) |

The **quality_risk** flag is raised when the final quality score falls below 50.

### Example Interpretation
A supplier with a 0.3 % defect rate, 0.1 % returns, and zero quality incidents in the
past year is rated Excellent.  A supplier with a 4 % defect rate and two customer
escapes in six months is rated Poor regardless of competitive pricing.

---

## 6. On-Time Delivery

### Definition
On-time delivery (OTD) is the percentage of purchase orders fulfilled by the
contractually agreed delivery date without partial shipments or buyer-approved
extensions.

### Why It Matters
Late deliveries propagate through the supply chain, causing production line stoppages,
expedite freight costs, and customer SLA breaches.  OTD is typically one of the highest-
weighted KPIs in supplier scorecards.

### Typical Evaluation Criteria
| OTD % | Base Score | Rating |
|---|---|---|
| ≥ 97 % | 100 | Excellent |
| 92–96.9 % | 80 | Good |
| 85–91.9 % | 60 | Acceptable |
| 75–84.9 % | 40 | Poor |
| < 75 % | 20 | Critical |

An additional penalty of up to −15 points is applied for average delay days > 0
(1 point per day, capped at 15).  The **delivery_risk** flag is raised when the
final delivery score falls below 50.

**Average delay days** (for late shipments) provides a complementary view.
A supplier with 90 % OTD but average delays of only 1 day is less risky than one
with 90 % OTD and average delays of 10 days.

### Example Interpretation
A supplier with 94 % OTD and an average delay of 0.5 days scores Good.
A supplier with 88 % OTD and average delays of 7 days scores Acceptable–Poor,
signalling structural scheduling problems.

---

## 7. Cost Competitiveness

### Definition
Cost competitiveness measures how a supplier's quoted prices and total cost of ownership
(TCO) compare to market benchmarks and peer suppliers for the same category.

### Why It Matters
Price is rarely the only factor, but it is always a factor.  Procurement must balance
unit cost against quality, reliability, and risk.  An outlier-cheap supplier often
signals hidden quality or reliability trade-offs.

### Typical Evaluation Criteria
| Dimension | Description |
|---|---|
| Unit price vs. benchmark | % above or below market mid-point |
| Payment terms | Standard net-30 vs. supplier-demanded prepayment |
| Volume discount structure | Availability and depth of tiered pricing |
| Currency and FX risk | Whether prices are USD-fixed or local-currency indexed |
| TCO factors | Freight, customs, rework, warranty, expedite costs |

### Example Interpretation
A supplier quoted 8 % above benchmark but with a 99 % OTD and zero defect history may
deliver lower TCO than a benchmark-priced supplier with 3 % defects and regular
expedite freight charges.

---

## 8. Financial Stability

### Definition
Financial stability assesses a supplier's ability to sustain operations, invest in
capacity, and honour contractual obligations without insolvency risk.

### Why It Matters
Supplier financial failure is a leading cause of catastrophic supply chain disruption.
A supplier that goes insolvent mid-PO leaves buyers with no recourse, tooling locked at
the facility, and urgent resourcing needs.

### Typical Evaluation Criteria
| Signal | Strong (sub-score) | Moderate (sub-score) | Weak (sub-score) |
|---|---|---|---|
| Credit rating | AAA / AA / A (100) | BBB / BB (70) | B / CCC / C (40); D / NR (10) |
| Years in business | ≥ 15 yrs (100) | 7–14 yrs (70); 3–6 yrs (40) | < 3 yrs (10) |
| Annual revenue (USD) | ≥ $500 M (100) | $10 M–$499 M (60–80) | < $1 M (20) |
| Debt / EBITDA | < 2× | 2–4× | > 4× |
| Days Sales Outstanding | < 45 | 45–75 | > 75 |

The three sub-scores are averaged equally.  The **financial_risk** flag is raised
when the composite financial score falls below 50.

### Example Interpretation
A supplier with an A credit rating, 20 years in business, and $300 M revenue is
financially robust.  A supplier with a B credit rating, 4 years in business, and
$2 M revenue represents a material insolvency risk and warrants enhanced monitoring,
shorter payment terms, and supply chain insurance.

---

## 9. Geographic Risk

### Definition
Geographic risk captures the macro-level risks associated with the country or region
where a supplier's facilities are located.  This includes geopolitical instability,
natural disaster exposure, trade policy risk, and infrastructure reliability.

### Why It Matters
A supplier's own operations may be excellent but still be disrupted by factors entirely
outside their control — wars, port closures, earthquake zones, export bans, or power
grid failures.

### Typical Evaluation Criteria
| Risk Type | Examples |
|---|---|
| Geopolitical | Armed conflict, sanctions, diplomatic breakdown |
| Natural disaster | Seismic zones, flood plains, typhoon belts |
| Trade policy | Tariffs, export controls, ITAR, EAR restrictions |
| Infrastructure | Port congestion, road/rail reliability, energy stability |
| Labour | Strike propensity, labour law enforcement |

**Geographic risk score** is typically expressed on a 0–10 scale (10 = highest risk).
A score above 7 triggers enhanced sourcing review and dual-source recommendation.

### Example Interpretation
A supplier in a politically stable, low-seismic, WTO-member country with modern port
infrastructure scores 2/10 geographic risk.  A supplier in a conflict-adjacent region
with intermittent power supply and limited export compliance scores 8/10.

---

## 10. ESG & Sustainability

### Definition
ESG (Environmental, Social, Governance) metrics assess a supplier's environmental
footprint, labour practices, community impact, and governance quality.

### Why It Matters
ESG failures cascade into brand, legal, and regulatory risk for the buying organization.
Regulators in the EU, UK, and US increasingly require supply chain ESG due diligence
(e.g., CSDDD, UK Modern Slavery Act, SEC climate disclosure).

### Typical Evaluation Criteria
| Pillar | Indicators |
|---|---|
| Environmental | Carbon footprint, energy intensity, waste management, water usage |
| Social | Living wage compliance, child/forced labour policy, H&S record |
| Governance | Anti-corruption policy, board independence, whistleblower protection |

**ESG score** is normalised to 0–100.  Sustainability certifications (e.g., ISO 14001,
SA8000, B-Corp) provide objective validation of self-reported ESG claims.

### Example Interpretation
A supplier with an ESG score of 82 and ISO 14001 + SA8000 certifications demonstrates
strong sustainability posture.  A supplier with an ESG score of 20 and a history of
environmental violations is a reputational liability.

---

## 11. Regulatory Compliance

### Definition
Regulatory compliance measures adherence to applicable laws, standards, and trade
regulations — including product safety, environmental regulations, export controls, and
labour laws.

### Why It Matters
Non-compliant suppliers expose buyers to customs seizures, regulatory fines, product
recalls, and import bans.  Compliance failures by suppliers often become the legal
liability of the purchasing organisation under extended producer responsibility laws.

### Typical Evaluation Criteria
| Area | What is checked |
|---|---|
| Export controls | ITAR, EAR, CCL classification; end-use certification |
| Product compliance | RoHS, REACH, PROP 65, CE/FCC marking |
| Trade sanctions | OFAC, EU, UN sanctions lists — supplier and UBO screening |
| Labour law | ILO core conventions, local minimum wage, working hours |
| Environmental | WEEE, packaging regulations, VOC emission limits |

**Regulatory violations in the past 3 years** is a primary indicator.
Export control compliance is a binary gate for controlled-goods suppliers.

### Example Interpretation
A supplier with zero violations, full REACH documentation, and current export
authorisations scores Excellent on compliance.  A supplier with two environmental
violations and an outstanding ITAR audit finding scores Poor.

---

## 12. Business Continuity

### Definition
Business continuity assesses a supplier's ability to maintain supply through
disruptions — natural disasters, cyber-attacks, fire, pandemic, or key-person loss.

### Why It Matters
Without a business continuity plan (BCP), even a brief disruption at a critical
supplier can shut down a buyer's production line.  A single-source supplier without
BCP is a strategic vulnerability.

### Typical Evaluation Criteria
| Element | Strong | Weak |
|---|---|---|
| BCP document | Current, tested, board-approved | Absent or untested |
| Recovery Time Objective | < 48 hours for critical processes | > 7 days |
| Backup production site | Yes, within 500 km | None |
| Cyber resilience | ISO 27001; annual pen test | No documented controls |
| Insurance | Business interruption cover ≥ 12 months revenue | Minimal or none |

### Example Interpretation
A supplier with a tested BCP, a secondary production facility, ISO 27001 certification,
and 12-month business interruption insurance is rated high resilience.  A single-site
supplier with no BCP and no cyber controls is rated critical risk.

---

## 13. Innovation Capability

### Definition
Innovation capability measures a supplier's investment in R&D, their product/process
development velocity, and readiness to co-develop next-generation solutions.

### Why It Matters
Procurement is increasingly expected to contribute strategic value, not just cost
reduction.  Suppliers with strong innovation capability become competitive advantages;
those that stagnate become technology liabilities.

### Typical Evaluation Criteria
| Metric | Strong | Acceptable | Weak |
|---|---|---|---|
| R&D spend (% of revenue) | ≥ 5 % | 2–4.9 % | < 2 % |
| Patents filed (last 3 yrs) | ≥ 5 | 1–4 | 0 |
| NPI cycle time | < 6 months | 6–12 months | > 12 months |
| Technology roadmap | Published and aligned to buyer | Informal | None |
| Co-development history | Active JDAs with OEMs | Ad-hoc | None |

### Example Interpretation
A supplier investing 6 % of revenue in R&D with 8 patents filed in the last 3 years
and an active joint development agreement with a Tier 1 OEM is rated Excellent for
innovation.  A supplier with zero R&D spend and no patents is rated Weak and is
unlikely to keep pace with technology demands over a 5-year horizon.

---

## 14. Data Quality & Confidence

### Definition
Data quality measures the completeness and reliability of the supplier record used
as input to the profiling and scoring workflow.  Confidence level is a derived label
that signals how much weight analysts and agents should place on the computed scores.

### Why It Matters
Scoring a supplier with only 30 % of expected data fields populated produces misleading
results.  Buyers need to know when scores are based on rich, verified data versus sparse
or partially estimated inputs, so they can apply appropriate scrutiny before making
sourcing decisions.

### Typical Evaluation Criteria
| Data Completeness % | Confidence Level | Interpretation |
|---|---|---|
| ≥ 80 % | High | Scores are reliable; proceed with sourcing evaluation |
| 50–79 % | Medium | Scores are indicative; validate key missing fields before committing |
| < 50 % | Low | Scores are unreliable; data enrichment required before use |

The **low_data_confidence** flag is raised automatically when completeness falls
below 50 %.  Missing fields are enumerated in the `missing_fields` output.

### Remediation Steps for Low Confidence Profiles
1. Identify which fields are listed in `missing_fields`.
2. Request the information directly from the supplier via RFI / RFQ.
3. Cross-reference with third-party databases (Dun & Bradstreet, EcoVadis, etc.).
4. Re-run the scoring workflow after data enrichment.

### Example Interpretation
A supplier profile with 95 % data completeness and a High confidence level can be
presented directly to the Procurement Committee.  A profile with 40 % completeness
and a Low confidence level should be flagged for data enrichment before any
supplier award decision is made.

---

## 15. Composite Scoring Model

### Definition
The composite score is a single weighted index that aggregates the five primary
procurement performance dimensions into one comparable number (0–100).

### Why It Matters
Procurement decisions often involve ranking multiple suppliers.  A composite score
provides a consistent, auditable basis for comparison that reflects the relative
priorities of the organisation.

### Default Scoring Weights
| Dimension | Default Weight | Rationale |
|---|---|---|
| On-Time Delivery | 25 % | Supply continuity is a primary operational priority |
| Quality Performance | 25 % | Defects drive rework, warranty, and customer-satisfaction costs |
| Production Capacity | 20 % | Headroom determines resilience to demand surges |
| Financial Stability | 15 % | Insolvency risk has a catastrophic impact on supply continuity |
| Regulatory Compliance | 15 % | Non-compliance creates legal and reputational exposure |

> Weights are defined in `scripts/generate_profile.py` (`SCORING_WEIGHTS`) and
> must always sum to 1.0.  An assertion in the module validates this at import time.

### Score Label Bands
| Score Range | Label |
|---|---|
| ≥ 85 | Excellent |
| 70–84 | Good |
| 50–69 | Acceptable |
| 30–49 | Poor |
| < 30 | Critical |

### Example Interpretation
A supplier scoring 91 composite is rated Excellent across all weighted dimensions
and is a strong candidate for strategic / preferred supplier status.  A supplier
scoring 43 composite is rated Poor and requires a formal improvement plan before
re-evaluation, or should be replaced with an alternative source.
