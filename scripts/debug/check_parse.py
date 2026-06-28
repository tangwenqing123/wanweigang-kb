"""检查解析结果"""
import json
from collections import Counter

with open("output/parsed_逻辑思维100讲.json", "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"总文章: {len(data)}")
print()

print("=== 前3篇样本 ===")
for a in data[:3]:
    print(f"  id={a['id']}")
    print(f"  title={a['title'][:60]}")
    print(f"  tags={a['tags']}")
    print(f"  chars={a['char_count']}")
    print()

print("=== 标签分布 ===")
tag_counts = Counter()
for a in data:
    for t in a["tags"]:
        tag_counts[t] += 1
for tag, count in tag_counts.most_common():
    print(f"  {tag}: {count}")

print()
print("=== 内容长度分布 ===")
lengths = [a["char_count"] for a in data]
avg = sum(lengths) / len(lengths)
print(f"  最短: {min(lengths)} chars")
print(f"  最长: {max(lengths)} chars")
print(f"  平均: {avg:.0f} chars")
print(f"  总字符: {sum(lengths):,}")

# 看看失败的PDF
all_ids = {a["id"] for a in data}
print("\n=== 失败文件 ===")
import re
from pathlib import Path
kb_dir = Path(r"C:\Users\25714\Desktop\总结\个人知识整理\365本听书内容整理\万维刚\逻辑思维100讲")
for f in sorted(kb_dir.glob("*.pdf")):
    fname = f.stem
    fname_clean = re.sub(r'\s*\(\d+\)$', '', fname)
    if fname_clean not in all_ids:
        print(f"  ❌ {f.name}")
