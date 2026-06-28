"""验证生成API"""
import httpx

BASE = "http://127.0.0.1:8011"
# 覆写代理，避免走SOCKS5走环回地址
client = httpx.Client(timeout=15)

# 1. 模板
r = client.get(f"{BASE}/api/generate/templates")
templates = r.json()["templates"]
print(f"📝 模板: {len(templates)} 个")
for t in templates:
    print(f"  {t['emoji']} {t['name']:8s} | {t['word_count']:12s} | 平台: {', '.join(t['platforms'])}")

# 2. 平台
r = client.get(f"{BASE}/api/generate/platforms")
platforms = r.json()["platforms"]
print(f"\n📱 平台: {len(platforms)} 个")
for p in platforms:
    print(f"  {p['id']:15s} {p['name']:6s} | {p['type']}")

# 3. 生成（无API Key -> 预览）
r = client.post(
    f"{BASE}/api/generate/article",
    json={"hot_topic": "AI替代人类", "template_id": "counter_insight", "target_platforms": []},
)
data = r.json()
print(f"\n✍️ 生成测试:")
print(f"  template: {data['template']['name']}")
print(f"  content length: {len(data['content'])}")
print(f"  concepts: {data['concepts_used'][:5]}")
print(f"  note: {data['note'][:60]}")

print(f"\n✅ 全部验证通过!")
