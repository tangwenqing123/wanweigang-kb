"""检查分析结果"""
import json

with open(r"C:\Users\25714\AppData\Local\Temp\ht2.json", encoding="utf-8") as f:
    d = json.load(f)

analyzed = sum(1 for t in d["data"] if t.get("is_analyzed"))
pending = sum(1 for t in d["data"] if not t.get("is_analyzed"))
print(f"Total: {d['total']}, Analyzed: {analyzed}, Pending: {pending}")

for t in d["data"]:
    if t.get("is_analyzed"):
        title = t.get("title", "")[:50]
        print(f"\n  ANALYZED: {title}")
        tj = t.get("topics_json", [])
        if tj and isinstance(tj, list):
            for a in tj:
                angle = a.get("angle", "")[:60]
                concept = a.get("concept", "")[:15]
                print(f"    [{concept}] {angle}")
