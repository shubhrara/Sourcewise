import json
from pathlib import Path
import os
import re

brain_dir = Path(r"C:\Users\shubhra jadhav\.gemini\antigravity-ide\brain")

found_files = {}

for transcript_file in brain_dir.rglob("transcript_full.jsonl"):
    with open(transcript_file, 'r', encoding='utf-8') as f:
        for line in f:
            if "write_to_file" in line and "frontend" in line:
                data = json.loads(line)
                if "tool_calls" in data:
                    for call in data["tool_calls"]:
                        if call.get("name") == "write_to_file":
                            args = call.get("args", {})
                            if isinstance(args, str):
                                try:
                                    args = json.loads(args)
                                except:
                                    continue
                            
                            target = args.get("TargetFile", "")
                            # Match things like 1_Dashboard.py, 2_Supplier_Analysis.py
                            if re.search(r'frontend[/\\]pages[/\\]\d+_.+\.py$', target):
                                content = args.get("CodeContent", "")
                                if content:
                                    found_files[target] = content

# Write the found files back out
for target, content in found_files.items():
    # normalize path
    if "d:" not in target.lower():
        out_path = Path(r"d:\shubhra jadhav\Kaggle\AI Analyst") / target
    else:
        out_path = Path(target)
        
    print(f"Restoring {out_path}")
    os.makedirs(out_path.parent, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(content)

print(f"Restored {len(found_files)} files.")
