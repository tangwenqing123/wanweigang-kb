"""测试热点管线"""
import httpx, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8011"
# proxy=None 强制不走系统代理
client = httpx.Client(timeout=120, proxy=None)

# 1. 检查源
r = client.get(f"{BASE}/api/hot/sources")
sources = r.json()["sources"]
print(f"源: {len(sources)} 个")
domestic = sum(1 for s in sources if s["type"] == "domestic")
inter = sum(1 for s in sources if s["type"] == "international")
print(f"  国内: {domestic}  国际: {inter}")

# 编辑推荐
print(f"\n编辑推荐:")
print(f"  {r.json()['editorial_recommendation'][:80]}...")

# 2. 执行抓取
print("\n=== 开始抓取 ===")
r = client.post(f"{BASE}/api/hot/fetch")
d = r.json()
print(f"总获取: {d.get('total_fetched', 0)}")
print(f"新保存: {d.get('saved', 0)}")
print(f"\n高分热点:")
for h in d.get("highlights", [])[:8]:
    print(f"  [{h['score']}] {h['title'][:55]}  ({h['source']})")
print(f"\n统计: {d.get('stats', {})}")

# 3. 查看热点列表
r = client.get(f"{BASE}/api/hot/topics")
data = r.json()
print(f"\n=== 热点列表: {data['total']} 条 ===")
for t in data["data"][:10]:
    print(f"  [{t['hot_score']}] {t['title'][:55]}  [{t['source_name']}]")

# 4. 查看待分析
r = client.get(f"{BASE}/api/hot/pending")
pending = r.json()
print(f"\n=== 待分析: {pending['total']} 条 ===")

print("\n✅ 管线测试完成")
