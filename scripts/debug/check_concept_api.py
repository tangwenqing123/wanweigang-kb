"""测试概念→文章接口"""
import json
with open(r"C:\Users\25714\AppData\Local\Temp\concept.json", encoding="utf-8") as f:
    d = json.load(f)
print("concept:", d.get("concept"))
print("total:", d.get("total"))
for a in d.get("articles", [])[:5]:
    print(f"  - {a['title'][:45]}")
