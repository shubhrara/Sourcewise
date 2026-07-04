# Supplier Weighted Scoring & Evaluation Methodology

This reference document explains the mathematical formulas, scoring methodologies, and weighting schemes utilized by the `supplier_scoring_skill` to rank and compare suppliers objectively.

---

## 1. Weighted Scoring Methodology

A weighted scoring system evaluates suppliers across multiple qualitative and quantitative dimensions by allocating a specific relative importance (weight) to each dimension. The weights sum to exactly $1.0$ (or $100\%$).

### Formula
The composite score $C$ for a supplier is calculated as the sum of its normalised dimensional scores multiplied by their corresponding weights:

$$C = \sum_{i=1}^{n} (S_i \times W_i)$$

Where:
* $S_i$ = Normalised score for dimension $i$ (on a $0$ to $100$ scale)
* $W_i$ = Weight assigned to dimension $i$ (where $\sum_{i=1}^{n} W_i = 1.0$)
* $n$ = Total number of evaluation dimensions

---

## 2. Normalisation Techniques

Supplier evaluations combine metrics with different units of measure (e.g., percentages, days, ratings). Normalisation maps these disparate inputs into a standard $[0, 100]$ interval.

### A. Absolute Normalisation
For raw data that is already expressed as a score or percentage between $0$ and $100$ (such as On-Time Delivery %):
* The score is clamped to the boundary limits:
$$S_{norm} = \max(0.0, \min(100.0, S_{raw}))$$

### B. Benchmark-Relative Normalisation
Used to score a supplier's raw metric relative to an established target benchmark (e.g., comparing actual lead time or price variance against a target):
$$S_{norm} = \left( \frac{S_{raw}}{\text{Benchmark}} \right) \times 100$$
* High-performing outcomes can exceed $100$ (capped at $120.0$).
* Low-performing outcomes are capped at $0.0$.

### C. Min-Max Normalisation
Used to compare a group of suppliers against each other by mapping the lowest scoring supplier to $0$ and the highest to $100$:
$$S_{norm} = \left( \frac{S_{raw} - \text{Min}}{\text{Max} - \text{Min}} \right) \times 100$$
* If $\text{Max} = \text{Min}$, the normalised score defaults to $50.0$.

---

## 3. Category Weighting Models

Different procurement categories require different risk and performance priorities. Default category weighting models align dimensions with standard procurement requirements:

| Evaluation Dimension | Direct Materials | Logistics Services | Software & IT | Critical Components | General Commodities |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Quality Performance** | 35% | 20% | 25% | 40% | 25% |
| **On-Time Delivery** | 25% | 40% | 15% | 10% | 25% |
| **Production Capacity** | 20% | 20% | 10% | 20% | 20% |
| **Regulatory Compliance**| 10% | 10% | 35% | 15% | 15% |
| **Financial Stability** | 10% | 10% | 15% | 15% | 15% |

---

## 4. Benchmark Calculations & Variance

Variance ($V$) measures the gap between the supplier's normalised performance and the established industry benchmark:

$$V = S_{norm} - \text{Benchmark}$$

### Interpretation
* **Positive Variance ($V > 0$):** Supplier exceeds the benchmark target. Represents a potential competitive advantage.
* **Negative Variance ($V < 0$):** Supplier falls short of the benchmark. Represents a performance gap requiring monitoring or corrective action.
* **Zero Variance ($V = 0$):** Supplier meets expectations exactly.

---

## 5. Supplier Ranking & Tie-Breaking Rules

When comparing multiple suppliers, composite scores may tie. A multi-stage tie-breaking hierarchy ensures ranking is consistent and objective:

1. **Primary Tie-Breaker (Dimension Priority):** Compare individual scores of priority dimensions in order:
   $$\text{Quality} \rightarrow \text{Delivery} \rightarrow \text{Compliance}$$
2. **Secondary Tie-Breaker (Confidence):** If still tied, the supplier with the higher data completeness/confidence score is ranked higher.
3. **Tertiary Tie-Breaker (Alphabetical):** If still tied, the supplier names are compared alphabetically to guarantee a stable ranking order.

---

## 6. Interpretation of Composite Scores & Tiers

The composite score determines the procurement recommendation tier:

* **Preferred Supplier ($\ge 85.0$):** Strategic partners with outstanding records. Sourcing should be consolidated here.
* **Approved Supplier ($70.0 - 84.9$):** Capable partners meeting requirements. Approved for standard procurement activities.
* **Approved with Monitoring ($50.0 - 69.9$):** Moderate performance. Approved with continuous monitoring and periodic performance reviews.
* **Conditional Approval ($35.0 - 49.9$):** Supplier is underperforming. Approved conditionally on implementing an approved Corrective Action Plan (CAP).
* **Do Not Approve ($< 35.0$):** Supplier fails to meet minimum procurement standards. Do not award contracts; identify sourcing alternatives.

---

## 7. Score Confidence

The confidence score propagates raw data completeness (e.g. fraction of missing fields in the profile) to prevent decisions based on sparse information.
* **High Confidence ($\ge 80\%$):** Highly complete data; scores are reliable for strategic contracting.
* **Medium Confidence ($50\% - 79\%$):** Sparse data in some non-critical dimensions. Verify key gaps before award.
* **Low Confidence ($< 50\%$):** Critical information missing. Score is purely indicative and should not be used for procurement awards.
