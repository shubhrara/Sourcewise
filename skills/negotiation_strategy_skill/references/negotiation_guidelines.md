# Procurement Negotiation Strategy Guidelines

This reference guide details the analytical frameworks, leverage models, pricing target calculation rules, and concession planning strategies used by the `negotiation_strategy_skill` to prepare data-driven procurement negotiations.

---

## 1. Leverage & Power Balance Analysis

Negotiation power is determined by the relative dependence between buyer and supplier. Understanding power dynamics prevents over-aggressive demands when vulnerable or under-negotiating when dominant.

### Power Balance Dimensions
* **Buyer Power Drivers:** High annual spend volume, low switching costs, highly competitive supplier market, strong alternative options (BATNA).
* **Supplier Power Drivers:** Monopoly/Oligopoly market structure, high or prohibitive switching costs, proprietary technology/IP, high capacity utilization.

### Net Leverage Classifications
1. **Buyer Dominant ($\text{Buyer Power} - \text{Supplier Power} > +15$):** Buyer holds strong commercial leverage. Pursue aggressive target pricing, volume rebates, and payment term extensions.
2. **Balanced ($\text{Net Difference } \pm 15$):** Equal commercial standing. Pursue win-win collaborative cost reductions and long-term volume commitments.
3. **Supplier Dominant ($\text{Supplier Power} - \text{Buyer Power} > +15$):** Supplier holds strong market power. Focus on supply security, risk mitigation, and total cost of ownership (TCO) optimization rather than pure price cuts.

---

## 2. Kraljic Portfolio Matrix Mapping

The Kraljic Matrix categorizes procurement spend into four quadrants based on supply risk and financial impact:

| Quadrant | Spend Level | Supply Risk | Recommended Strategy | Primary Negotiation Tactics |
| :--- | :---: | :---: | :--- | :--- |
| **Leverage** | High | Low | Maximize Commercial Value | Reverse auctions, volume bundling, aggressive target pricing, open-book audits. |
| **Strategic** | High | High | Long-Term Partnership | Collaborative value engineering, joint process improvement, gain-sharing rebates. |
| **Bottleneck** | Low | High | Ensure Supply Security | Buffer stock commitment, long-term capacity reservation, alternate part redesign. |
| **Non-Critical** | Low | Low | Simplify & Automate | E-procurement cataloging, standardized terms, Vendor-Managed Inventory (VMI). |

---

## 3. BATNA (Best Alternative To a Negotiated Agreement)

A robust BATNA establishes the buyer's true walk-away baseline.

### BATNA Hierarchy
* **Strong BATNA:** Fully qualified alternate supplier available at a lower or equal unit price. Walk-away ceiling is strictly enforced.
* **Moderate BATNA:** Alternate supplier available within 5% of quoted price. Moderately firm walk-away position.
* **Weak / None BATNA:** No immediate alternate supplier available (or high switching costs). Walk-away price must be carefully calibrated to avoid supply disruption.

---

## 4. Pricing Target Calculation Formulas

Target prices are calculated deterministically using quoted prices, market benchmark prices, and net leverage:

### A. Realistic Target Price ($P_{target}$)
$$\text{Buyer Dominant: } P_{target} = \min(P_{benchmark}, P_{quoted} \times 0.90)$$
$$\text{Balanced: } P_{target} = \min(P_{benchmark}, P_{quoted} \times 0.94)$$
$$\text{Supplier Dominant: } P_{target} = \min(P_{benchmark} \times 1.02, P_{quoted} \times 0.97)$$

### B. Stretch Target Price ($P_{stretch}$)
$$\text{Buyer Dominant: } P_{stretch} = \min(P_{benchmark} \times 0.95, P_{quoted} \times 0.85)$$
$$\text{Balanced: } P_{stretch} = \min(P_{benchmark} \times 0.90, P_{quoted} \times 0.88)$$

### C. Walk-Away Price ($P_{walk}$)
The maximum price ceiling above which the buyer should pause or exit negotiation:
$$\text{With Strong BATNA: } P_{walk} = P_{BATNA}$$
$$\text{Without BATNA: } P_{walk} = P_{quoted} \times 0.98 \text{ to } 1.02$$

---

## 5. Concession Planning & Trade-off Matrix

Never make a concession without securing a corresponding counter-concession ("Give-Get Principle").

### Standard Concession Pairs
1. **Give:** Multi-Year Contract Commitment (2–3 Years) $\rightarrow$ **Get:** 5% Annual Unit Price Discount.
2. **Give:** Shorter Payment Terms (Net 30 vs Net 60) $\rightarrow$ **Get:** 2% Cash Discount.
3. **Give:** Exclusive Volume Allocation $\rightarrow$ **Get:** Free DDP Freight & On-Site Safety Stock Buffer.
4. **Give:** Demand Forecast Visibility $\rightarrow$ **Get:** Guaranteed Lead Time SLA & Penalty Clauses.

---

## 6. Negotiation Priority Matrix

Terms are prioritized to ensure critical objectives are secured during live negotiations:

* **High Priority (Must-Have):** Unit price target, payment terms (Net 60), critical quality SLA.
* **Medium Priority (Important):** Volume rebates, freight terms (Incoterms DDP), warranty extension.
* **Low Priority (Tradeable):** Contract duration, logo placement, non-critical reporting cadence.
