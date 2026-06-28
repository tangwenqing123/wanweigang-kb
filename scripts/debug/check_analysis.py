"""检查热点分析结果"""
import json

with open(r"C:\Users\25714\AppData\Local\Temp\ht.json", encoding="utf-8") as f:
    data = json.load(f)

print(f"总热点: {data['total']}")
for t in data["data"][:8]:
    score = t.get("hot_score", 0)
    title = t.get("title", "")[:45]
    source = t.get("source_name", "?")
    analyzed = t.get("is_analyzed", 0)
    topics = t.get("topics_json", [])
    preview = ""
    if topics and isinstance(topics, list):
        angles = [a.get("angle", "")[:25] for a in topics[:2]]
        preview = " | ".join(angles)
    print(f"  [{score}] {title}")
    print(f"       {source} | 已分析={analyzed} | {preview}")
    if analyzed:
        print(f"       Angles: {preview}")
