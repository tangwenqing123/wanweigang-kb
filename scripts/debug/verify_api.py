"""验证API"""
import httpx, json

BASE = "http://127.0.0.1:8011"

# 1. 统计
r = httpx.get(f"{BASE}/api/graph/stats")
print("📊 统计:", r.json())

# 2. 共振搜索
r = httpx.post(
    f"{BASE}/api/resonate",
    json={"hot_topic": "AI替代人类"},
)
print(f"\n🎯 共振 [AI替代人类]: {r.json()['total']} 篇")
for a in r.json()["articles"][:5]:
    print(f"   - {a['title']} [{', '.join(a.get('tags',[]))}]")

# 3. 选题生成
r = httpx.post(
    f"{BASE}/api/topics",
    json={"hot_topic": "AI替代人类", "source_article_ids": []},
)
print(f"\n📝 选题生成:")
for t in r.json()["topics"]:
    print(f"  [{t['concepts'][0] if t['concepts'] else '-'}] {t['title']}")

# 4. 图谱数据
r = httpx.get(f"{BASE}/api/graph/")
g = r.json()
print(f"\n🕸️ 图谱: {len(g['nodes'])} 节点, {len(g['edges'])} 边")

# 统计类别分布
from collections import Counter
cats = Counter(n['category'] for n in g['nodes'])
print("  分类分布:", dict(cats.most_common(8)))
