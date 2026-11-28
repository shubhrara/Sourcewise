# Procurement Risk Evaluation Framework

This document details the multi-dimensional risk assessment framework utilized by the `risk_assessment_skill` to evaluate, score, and mitigate supplier and supply chain risks.

---

## 1. 10 Risk Evaluation Dimensions

The risk assessment engine evaluates suppliers across ten distinct operational, financial, and strategic risk domains:

| Dimension | Description | Primary Metric Drivers |
| :--- | :--- | :--- |
| **1. Financial Risk** | Risk of supplier insolvency or bankruptcy | Credit rating, revenue size, operating history |
| **2. Operational Risk** | Risk of delivery delays, defects, or capacity bottlenecks | On-time delivery %, defect rate %, capacity utilisation |
| **3. Geographic Risk** | Risk stemming from country-level logistics & infrastructure | Regional infrastructure score, port proximity |
| **4. Geopolitical Risk** | Exposure to trade wars, sanctions, tariffs, or political instability | Geopolitical stability index, trade regulation status |
| **5. Supplier Dependency** | Vulnerability from sole-source or single-source reliance | Single/sole source indicator, tooling ownership |
| **6. ESG Risk** | Exposure to environmental, labor, or governance violations | ESG scorecard rating, sustainability certifications |
| **7. Compliance Risk** | Risk of legal penalties or trade regulation non-compliance | Past regulatory violations (3 years), ITAR/EAR compliance |
| **8. Cybersecurity Risk** | Vulnerability to data breaches or supply chain cyberattacks | Cyber certifications (ISO 27001, SOC 2) |
| **9. Business Continuity** | Preparedness for emergency disruptions | Documented and audited Business Continuity Plan (BCP) |
| **10. Natural Disaster** | Facility exposure to floods, earthquakes, or severe weather | Disaster hazard zone classification |

---

## 2. 5x5 Likelihood $\times$ Impact Risk Matrix

Each dimension is evaluated on a $5 \times 5$ risk matrix to calculate a matrix score ($1$ to $25$):

$$\text{Matrix Score} = \text{Likelihood} \times \text{Impact}$$

### Likelihood Scale (1 to 5)
1. **Rare (1):** Highly unlikely ($< 10\%$ probability).
2. **Unlikely (2):** Low probability ($10\% - 30\%$).
3. **Possible (3):** Moderate probability ($31\% - 60\%$).
4. **Likely (4):** High probability ($61\% - 85\%$).
5. **Almost Certain (5):** Expected to occur ($> 85\%$).

### Impact Scale (1 to 5)
1. **Negligible (1):** Minor inconvenience; negligible financial/operational impact ($< \$10\text{k}$).
2. **Minor (2):** Easily manageable disruption; minor cost impact ($\$10\text{k} - \$50\text{k}$).
3. **Moderate (3):** Production delay or quality issue requiring intervention ($\$50\text{k} - \$250\text{k}$).
4. **Major (4):** Major production stoppage or supply chain bottleneck ($\$250\text{k} - \$1\text{M}$).
5. **Catastrophic (5):** Severe disruption, regulatory shutdown, or severe brand damage ($> \$1\text{M}$).

---

## 3. Severity & Mitigation Priority Mapping

| Matrix Score ($L \times I$) | Severity Rating | Mitigation Priority | Required Action |
| :---: | :---: | :---: | :--- |
| **1 – 4** | **Low** | **Low** | Routine monitoring; standard contractual terms. |
| **5 – 9** | **Medium** | **Medium** | Regular periodic review; standard buffer inventory. |
| **10 – 15** | **High** | **High** | Executive visibility; mandate formal mitigation plan. |
| **16 – 20** | **Critical** | **Critical** | Immediate executive action; dual-sourcing required. |
| **21 – 25** | **Critical** | **Urgent** | Immediate intervention or active supplier replacement. |

---

## 4. Overall Composite Risk Score & Rating

The composite risk score ($R$) is a weighted sum of all ten individual dimension risk scores (scaled $0$ to $100$):

$$R = \sum_{i=1}^{10} (S_i \times W_i)$$

### Default Dimension Weights ($W_i$)
* Financial Risk: 15%
* Operational Risk: 15%
* Compliance Risk: 15%
* Geographic Risk: 10%
* Geopolitical Risk: 10%
* Supplier Dependency: 10%
* Business Continuity: 10%
* ESG Risk: 5%
* Cybersecurity Risk: 5%
* Natural Disaster Exposure: 5%

### Overall Risk Classification
* **Low Risk ($0.0 - 29.9$):** Supplier has a robust risk posture across all dimensions.
* **Medium Risk ($30.0 - 49.9$):** Acceptable risk profile; standard mitigation protocols apply.
* **High Risk ($50.0 - 69.9$):** Significant risk exposure; requires corrective action plan prior to strategic award.
* **Critical Risk ($\ge 70.0$):** Severe risk exposure; requires dual-sourcing or replacement.
