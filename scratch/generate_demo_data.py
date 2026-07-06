import json
import random
import os
from pathlib import Path
from datetime import datetime, timedelta

def main():
    random.seed(42)
    
    # 1. Setup Directories
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"
    data_dir.mkdir(exist_ok=True)
    
    # 2. Define Category mapping
    categories = [
        "Electronics", "Mechanical Components", "Packaging", 
        "Logistics", "Industrial Equipment", "Raw Materials"
    ]
    
    countries_regions = [
        ("Taiwan", "East Asia"), ("Germany", "Europe"), ("United States", "North America"),
        ("Vietnam", "Southeast Asia"), ("Japan", "East Asia"), ("China", "East Asia"),
        ("Brazil", "South America"), ("India", "South Asia"), ("South Korea", "East Asia"),
        ("France", "Europe")
    ]
    
    cert_options = ["ISO 9001", "ISO 14001", "ISO 45001", "ISO 27001", "IATF 16949", "RoHS", "REACH"]
    processes = ["Injection Molding", "CNC Milling", "SMT Assembly", "Stamping", "Laser Cutting", "Anodizing"]
    erp_options = ["SAP S/4HANA", "Oracle NetSuite", "Microsoft Dynamics 365", "Infor CloudSuite", "Epicor ERP"]
    
    # 3. Generate 20 Suppliers
    suppliers = []
    supplier_ids = [f"SUP-{i:03d}" for i in range(1, 21)]
    
    # Specific supplier profiles to meet test scenarios
    # SUP-001: Highest scoring / strategic
    # SUP-002: Excellent quality, weak financials
    # SUP-003: Outstanding ESG, poor delivery
    # SUP-004: Sole-source / high risk
    # SUP-005: New supplier
    # SUP-006: Average supplier
    
    for i in range(1, 21):
        sup_id = f"SUP-{i:03d}"
        country, region = random.choice(countries_regions)
        primary_cat = categories[(i - 1) % len(categories)]
        secondary_cats = [c for c in categories if c != primary_cat and random.random() > 0.6]
        
        # Determine performance profile based on supplier classification
        if i == 1: # Highest scoring / strategic
            name = "Apex Semiconductor Solutions"
            country, region = "Taiwan", "East Asia"
            years = 18
            rev = 450_000_000.0
            credit = "A+"
            otd = 98.5
            defect = 0.05
            esg = 95.0
            innov = 96.0
            capacity = 1_000_000
            util = 78.0
            lead_time = 14
            cert = ["ISO 9001", "ISO 14001", "ISO 27001", "IATF 16949", "RoHS", "REACH"]
        elif i == 2: # Excellent quality, weak financials
            name = "Stellar Precision Tooling"
            country, region = "Germany", "Europe"
            years = 5
            rev = 3_000_000.0
            credit = "C"
            otd = 93.0
            defect = 0.02 # Outstanding quality
            esg = 82.0
            innov = 75.0
            capacity = 50_000
            util = 85.0
            lead_time = 21
            cert = ["ISO 9001", "RoHS"]
        elif i == 3: # Outstanding ESG, poor delivery
            name = "GreenLogistics Corp"
            country, region = "United States", "North America"
            years = 12
            rev = 95_000_000.0
            credit = "AA"
            otd = 72.0 # Poor delivery
            defect = 1.5
            esg = 98.0 # Outstanding ESG
            innov = 85.0
            capacity = 200_000
            util = 92.0
            lead_time = 30
            cert = ["ISO 14001", "ISO 45001"]
        elif i == 4: # Sole-source / high risk
            name = "Volatile Metals Vietnam"
            country, region = "Vietnam", "Southeast Asia"
            years = 3
            rev = 8_000_000.0
            credit = "B-"
            otd = 79.5
            defect = 3.2
            esg = 45.0
            innov = 30.0
            capacity = 120_000
            util = 95.0
            lead_time = 45
            cert = ["ISO 9001"]
        elif i == 5: # New supplier
            name = "Nova Components"
            country, region = "India", "South Asia"
            years = 1
            rev = 1_500_000.0
            credit = "NR"
            otd = 90.0
            defect = 1.0
            esg = 70.0
            innov = 80.0
            capacity = 100_000
            util = 40.0
            lead_time = 15
            cert = ["ISO 9001"]
        else: # Average and mixed suppliers
            name = f"Supplier Partner {i}"
            years = random.randint(3, 20)
            rev = float(random.choice([10_000_000, 50_000_000, 150_000_000]))
            credit = random.choice(["AAA", "AA", "A", "BBB", "BB", "B", "NR"])
            otd = round(random.uniform(82.0, 97.0), 1)
            defect = round(random.uniform(0.1, 4.0), 2)
            esg = round(random.uniform(50.0, 90.0), 1)
            innov = round(random.uniform(50.0, 90.0), 1)
            capacity = random.choice([50000, 150000, 500000])
            util = round(random.uniform(60.0, 90.0), 1)
            lead_time = random.randint(10, 40)
            cert = random.sample(cert_options, random.randint(1, 4))
            
        suppliers.append({
            "supplier_id": sup_id,
            "supplier_name": name,
            "country": country,
            "region": region,
            "industry": "Manufacturing",
            "primary_category": primary_cat,
            "secondary_categories": secondary_cats,
            "years_in_business": years,
            "annual_revenue_usd": rev,
            "credit_rating": credit,
            "production_capacity": capacity,
            "current_utilisation": util,
            "lead_time": lead_time,
            "manufacturing_processes": random.sample(processes, random.randint(1, 3)),
            "erp_system": random.choice(erp_options),
            "certifications": list(set(cert)),
            "esg_score": esg,
            "innovation_score": innov,
            "business_continuity_status": "Tested" if years > 5 else "Basic",
            "geographic_risk": round(random.uniform(1.0, 8.0), 1),
            "financial_risk": round(random.uniform(1.0, 8.0), 1),
            "compliance_status": "Compliant" if years > 2 else "Under Review",
            "delivery_performance": otd,
            "quality_metrics": defect,
            "scores": {
                "quality": float(100 - (defect * 10)),
                "delivery": float(otd),
                "capacity": float(100 - util),
                "financial": float(80 if credit in ("AAA", "AA", "A") else 50),
                "compliance": float(95 if years > 5 else 60)
            }
        })
        
    # Write suppliers.json
    with open(data_dir / "suppliers.json", "w", encoding="utf-8") as f:
        json.dump(suppliers, f, indent=4)
        
    # 4. Generate 10 RFQs
    rfqs = []
    for i in range(1, 11):
        rfq_id = f"RFQ-{i:03d}"
        cat = categories[(i - 1) % len(categories)]
        rfqs.append({
            "rfq_id": rfq_id,
            "category": cat,
            "product_description": f"Sourcing request for product matching {cat} standards.",
            "technical_requirements": "Compliance with specifications sheet ver 2.1.",
            "quantity": int(random.choice([1000, 5000, 25000])),
            "delivery_deadline": (datetime.now() + timedelta(days=60)).strftime("%Y-%m-%d"),
            "delivery_location": "Central Warehouse",
            "budget_range": f"${random.randint(10000, 500000)} USD",
            "target_unit_price": float(random.randint(10, 150)),
            "target_lead_time_days": random.choice([14, 21, 30]),
            "target_payment_terms_days": random.choice([30, 60, 90]),
            "required_incoterms": random.choice(["DDP", "FOB", "EXW"]),
            "required_certifications": ["ISO 9001"],
            "commercial_requirements": "Includes transit insurance.",
            "evaluation_criteria": "TCO: 50%, Quality: 30%, Delivery: 20%",
            "payment_terms": "Net 60"
        })
        
    with open(data_dir / "rfqs.json", "w", encoding="utf-8") as f:
        json.dump(rfqs, f, indent=4)

    # 5. Generate 50 Supplier Quotations (mapped to matching categories)
    quotes = []
    quote_counter = 1
    for rfq in rfqs:
        matching_sups = [s for s in suppliers if s["primary_category"] == rfq["category"] or rfq["category"] in s["secondary_categories"]]
        if not matching_sups:
            matching_sups = suppliers[:5] # fallback
            
        # Select 5 quotes per RFQ to get to 50 quotes total
        for sup in random.sample(matching_sups, min(5, len(matching_sups))):
            quote_id = f"Q-{quote_counter:03d}"
            # Realistic variance from target pricing
            unit_price = round(rfq["target_unit_price"] * random.uniform(0.85, 1.25), 2)
            lead_time = random.randint(rfq["target_lead_time_days"] - 5, rfq["target_lead_time_days"] + 15)
            
            quotes.append({
                "quote_id": quote_id,
                "supplier_id": sup["supplier_id"],
                "supplier_name": sup["supplier_name"],
                "rfq_id": rfq["rfq_id"],
                "unit_price": unit_price,
                "total_price": round(unit_price * rfq["quantity"], 2),
                "currency": "USD",
                "moq": int(rfq["quantity"] * random.choice([0.1, 0.2, 0.5])),
                "lead_time_days": lead_time,
                "warranty_months": random.choice([12, 24, 36]),
                "payment_terms_days": rfq["target_payment_terms_days"],
                "incoterms": rfq["required_incoterms"],
                "technical_compliance_pct": round(random.uniform(85.0, 100.0), 1),
                "commercial_compliance_pct": round(random.uniform(90.0, 100.0), 1),
                "certifications_provided": sup["certifications"],
                "validity_date": (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d"),
                "notes": "Standard business offer terms apply."
            })
            quote_counter += 1
            
    with open(data_dir / "quotes.json", "w", encoding="utf-8") as f:
        json.dump(quotes, f, indent=4)
        
    # 6. Generate Contracts
    contracts = []
    for i in range(1, 16):
        sup = random.choice(suppliers)
        rfq = random.choice(rfqs)
        status = random.choice(["Active", "Expired", "Completed"])
        contracts.append({
            "contract_id": f"CON-{i:03d}",
            "supplier_id": sup["supplier_id"],
            "supplier_name": sup["supplier_name"],
            "rfq_id": rfq["rfq_id"],
            "award_date": (datetime.now() - timedelta(days=random.randint(100, 500))).strftime("%Y-%m-%d"),
            "contract_value": float(random.randint(50000, 500000)),
            "currency": "USD",
            "status": status,
            "renewal_date": (datetime.now() + timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d"),
            "contract_duration_months": random.choice([12, 24]),
            "performance_rating": round(random.uniform(70.0, 98.0), 1)
        })
        
    with open(data_dir / "contracts.json", "w", encoding="utf-8") as f:
        json.dump(contracts, f, indent=4)

    # 7. Generate Risk Profiles (1 per supplier)
    risk_profiles = []
    for sup in suppliers:
        overall_score = round(
            (sup["geographic_risk"] * 1.5) + (sup["financial_risk"] * 1.5) + 
            ((100 - sup["esg_score"]) * 0.1) + ((100 - sup["delivery_performance"]) * 0.1)
        , 1)
        
        rating = "Low"
        if overall_score >= 60.0:
            rating = "Critical"
        elif overall_score >= 45.0:
            rating = "High"
        elif overall_score >= 25.0:
            rating = "Medium"
            
        risk_profiles.append({
            "supplier_id": sup["supplier_id"],
            "supplier_name": sup["supplier_name"],
            "financial_risk": float(sup["financial_risk"]),
            "operational_risk": round(random.uniform(1.0, 5.0), 1),
            "geographic_risk": float(sup["geographic_risk"]),
            "esg_risk": round((100 - sup["esg_score"]) / 10.0, 1),
            "cybersecurity_risk": round(random.uniform(1.0, 5.0), 1),
            "compliance_risk": round(random.uniform(1.0, 4.0), 1),
            "business_continuity_risk": round(random.uniform(1.0, 5.0), 1),
            "supply_chain_risk": round(random.uniform(1.0, 6.0), 1),
            "political_risk": round(random.uniform(1.0, 6.0), 1),
            "natural_disaster_risk": round(random.uniform(1.0, 7.0), 1),
            "overall_risk_score": overall_score,
            "overall_risk_rating": rating,
            "top_risk_factors": ["Facility location risk level", "ESG scorecard gap review needed"],
            "key_mitigations": ["Diversify supply chain nodes", "Implement quarterly financial health audits"]
        })
        
    with open(data_dir / "risk_profiles.json", "w", encoding="utf-8") as f:
        json.dump(risk_profiles, f, indent=4)

    # 8. Generate Supplier Performance History (12 months per supplier)
    history = {}
    for sup in suppliers:
        history[sup["supplier_id"]] = []
        base_otd = sup["delivery_performance"]
        base_defect = sup["quality_metrics"]
        base_util = sup["current_utilisation"]
        
        for m in range(12, 0, -1):
            date_str = (datetime.now() - timedelta(days=m * 30)).strftime("%Y-%m")
            history[sup["supplier_id"]].append({
                "month": date_str,
                "on_time_delivery_pct": round(max(0.0, min(100.0, base_otd + random.uniform(-3.0, 3.0))), 1),
                "defect_rate_pct": round(max(0.0, min(10.0, base_defect + random.uniform(-0.5, 0.5))), 2),
                "avg_delay_days": round(random.uniform(1.0, 5.0), 1),
                "customer_complaints": random.randint(0, 2),
                "capacity_utilisation": round(max(0.0, min(100.0, base_util + random.uniform(-5.0, 5.0))), 1),
                "quality_incidents": random.choice([0, 0, 0, 1])
            })
            
    with open(data_dir / "supplier_history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4)

    print(f"DEMO DATA GENERATION COMPLETE!")
    print(f"- Suppliers written: {len(suppliers)}")
    print(f"- RFQs written: {len(rfqs)}")
    print(f"- Quotes written: {len(quotes)}")
    print(f"- Contracts written: {len(contracts)}")
    print(f"- Risk profiles written: {len(risk_profiles)}")
    print(f"- Performance history entries: {len(history) * 12}")

if __name__ == "__main__":
    main()
