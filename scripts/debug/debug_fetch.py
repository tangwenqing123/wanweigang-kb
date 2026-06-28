"""调试热点抓取"""
import sys
sys.path.insert(0, ".")
from app.hot_crawler import fetch_from_web_search, RSS_FEED_MAP
from app.hot_sources import SOURCES

print("RSS映射:", len(RSS_FEED_MAP))
for name in RSS_FEED_MAP:
    print(f"  {name}: {RSS_FEED_MAP[name][:50]}...")

print("\n测试抓取:")
for s in SOURCES:
    in_rss = s.name in RSS_FEED_MAP
    print(f"\n[{s.source_type}] {s.name} (RSS={in_rss})")
    results = fetch_from_web_search(s)
    print(f"  结果数: {len(results)}")
    for r in results[:3]:
        print(f"  - {r['title'][:60]}")
    if any(results):
        break
