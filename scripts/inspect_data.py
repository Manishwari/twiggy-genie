import json
from pathlib import Path
for p in sorted(Path("data/raw").glob("*.json")):
    data=json.loads(p.read_text(encoding="utf-8-sig"))
    print(p.name,len(data))
    if data: print(json.dumps(data[0],indent=2,ensure_ascii=False))
