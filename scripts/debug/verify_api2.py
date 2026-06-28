"""API 快速验证"""
import httpx, json

BASE = "http://127.0.0.1:8011"

r = httpx.get(f"{BASE}/api/graph/stats")
print("📊 统计:", r.json())

r = httpx.post(f"{BASE}/api/resonate", json={"hot_topic": "AI替代人类"})
data = r.json()
print(f"\n🎯 共振 [AI替代人类]: {data['total']} 篇")
for a in data["articles"][:5]:
    print(f"   - {a['title']} | tags={a.get('tags',[])}")

r = httpx.post(f"{BASE}/api/topics", json={"hot_topic": "AI替代人类", "source_article_ids": []})
print(f"\n📝 选题:")
for t in r.json()["topics"]:
    concepts = ", ".join(t["concepts"][:3]) if t["concepts"] else "-"
    print(f"  [{concepts}] {t['title']}")

r = httpx.get(f"{BASE}/api/graph/")
g = r.json()
print(f"\n🕸️ 图谱: {len(g['nodes'])} 节点, {len(g['edges'])} 边")
print(f"   分类: auto={sum(1 for n in g['nodes'] if n['category']=='auto')}, 其他={sum(1 for n in g['nodes'] if n['category']!='auto')}")
print(f"\n✅ 验证完成!")
