"""查看中文热点分析结果"""
import json

with open(r"C:\Users\25714\AppData\Local\Temp\cn_check.json", encoding="utf-8") as f:
    d = json.load(f)

analyzed = [t for t in d["data"] if t.get("is_analyzed")]
print(f"中文热点: 总计{d['total']}, 已分析{len(analyzed)}")

for t in analyzed[:5]:
    score = t.get("hot_score", "?")
    title = t.get("title", "")[:40]
    print(f"\n[{score}] {title}")
    tj = t.get("topics_json", [])
    if tj and isinstance(tj, list):
        for a in tj[:2]:
            concept = a.get("concept", "")
            angle = a.get("angle", "")[:50]
            print(f"    [{concept}] {angle}")
