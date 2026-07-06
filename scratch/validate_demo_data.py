import json
from pathlib import Path
from datetime import datetime

def main():
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"
    
    # 1. Load files
    files = ["suppliers.json", "rfqs.json", "quotes.json", "contracts.json", "risk_profiles.json", "supplier_history.json"]
    data = {}
    
    for f_name in files:
        f_path = data_dir / f_name
        if not f_path.exists():
            print(f"Error: {f_name} does not exist!")
            return
        
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data[f_name] = json.load(f)
            print(f"Loaded {f_name} successfully ({len(data[f_name])} entries).")
        except Exception as e:
            print(f"Error loading {f_name}: {e}")
            return
            
    print("\n--- Running Referential Integrity & Consistency Validations ---")
    
    # Extract IDs
    supplier_ids = {s["supplier_id"] for s in data["suppliers.json"]}
    rfq_ids = {r["rfq_id"] for r in data["rfqs.json"]}
    
    # Validate Duplicate IDs
    if len(supplier_ids) != len(data["suppliers.json"]):
        print("FAIL: Duplicate supplier_ids detected.")
    else:
        print("PASS: Unique supplier_ids verified.")
        
    if len(rfq_ids) != len(data["rfqs.json"]):
        print("FAIL: Duplicate rfq_ids detected.")
    else:
        print("PASS: Unique rfq_ids verified.")
        
    # Validate Quotations
    quote_failures = 0
    for q in data["quotes.json"]:
        if q["supplier_id"] not in supplier_ids:
            print(f"FAIL: Quote {q['quote_id']} references invalid supplier_id: {q['supplier_id']}")
            quote_failures += 1
        if q["rfq_id"] not in rfq_ids:
            print(f"FAIL: Quote {q['quote_id']} references invalid rfq_id: {q['rfq_id']}")
            quote_failures += 1
            
    if quote_failures == 0:
        print("PASS: Referential integrity verified for all 50 quotes.")
    else:
        print(f"FAIL: {quote_failures} quote referential integrity issues found.")
        
    # Validate Contracts
    contract_failures = 0
    for c in data["contracts.json"]:
        if c["supplier_id"] not in supplier_ids:
            print(f"FAIL: Contract {c['contract_id']} references invalid supplier_id: {c['supplier_id']}")
            contract_failures += 1
        if c["rfq_id"] not in rfq_ids:
            print(f"FAIL: Contract {c['contract_id']} references invalid rfq_id: {c['rfq_id']}")
            contract_failures += 1
            
    if contract_failures == 0:
        print("PASS: Referential integrity verified for all contracts.")
    else:
        print(f"FAIL: {contract_failures} contract referential integrity issues found.")
        
    # Validate Risk Profiles
    risk_failures = 0
    risk_sups = {rp["supplier_id"] for rp in data["risk_profiles.json"]}
    for sid in supplier_ids:
        if sid not in risk_sups:
            print(f"FAIL: Supplier {sid} is missing a risk profile.")
            risk_failures += 1
            
    if risk_failures == 0:
        print("PASS: Risk profiles exist for every supplier.")
    else:
        print(f"FAIL: {risk_failures} risk profile mismatch issues found.")
        
    # Validate Supplier History
    history_failures = 0
    history_data = data["supplier_history.json"]
    for sid in supplier_ids:
        if sid not in history_data:
            print(f"FAIL: Supplier {sid} is missing historical performance data.")
            history_failures += 1
        else:
            entries = history_data[sid]
            if len(entries) != 12:
                print(f"FAIL: Supplier {sid} history does not contain 12 months (got {len(entries)}).")
                history_failures += 1
                
    if history_failures == 0:
        print("PASS: Complete 12-month performance history exists for every supplier.")
    else:
        print(f"FAIL: {history_failures} supplier history issues found.")
        
    print("\nVALIDATION RUN COMPLETED!")

if __name__ == "__main__":
    main()
