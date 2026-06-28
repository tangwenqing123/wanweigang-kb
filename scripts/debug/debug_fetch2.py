"""调试fetch_all_sources为什么返回0"""
import sys
sys.path.insert(0, ".")
from app.hot_crawler import fetch_all_sources

print("调用 fetch_all_sources...")
result = fetch_all_sources()
print(f"结果长度: {len(result)}")
print(f"结果类型: {type(result)}")
if not result:
    # 手动测试内部逻辑
    from app.hot_sources import SOURCES
    from app.hot_crawler import fetch_from_web_search, score_hot_topic, classify_topic
    print(f"SOURCES length: {len(SOURCES)}")
    for src in SOURCES:
        has_enabled = hasattr(src, "enabled")
        enabled = getattr(src, "enabled", True)
        print(f"  {src.name}: has_enabled={has_enabled}, enabled={enabled}")
        print(f"    type: {type(src).__name__}, dir: {[a for a in dir(src) if not a.startswith('_')]}")
