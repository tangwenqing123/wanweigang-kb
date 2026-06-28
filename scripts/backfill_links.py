"""回填内容关联 — 对已有热点匹配概念并建立 content_links"""
import sys
sys.path.insert(0, ".")
from app import database as db

conn = db.get_db()

# 1. 获取所有概念
concepts = conn.execute("SELECT id, name FROM concepts").fetchall()
print(f"知识库概念: {len(concepts)} 个")

# 2. 获取所有热点
hot_topics = conn.execute("SELECT id, title, summary FROM hot_topics").fetchall()
print(f"热点话题: {len(hot_topics)} 个")

# 3. 对每个热点，匹配概念
link_count = 0
for ht in hot_topics:
    hid, title, summary = ht["id"], ht["title"] or "", ht["summary"] or ""
    full_text = (title + " " + summary).lower()

    for c in concepts:
        cname = c["name"].lower()
        if cname in full_text:
            # 建立关联
            conn.execute(
                "INSERT OR IGNORE INTO hot_topic_concepts (hot_topic_id, concept_id) VALUES (?, ?)",
                (hid, c["id"]),
            )
            conn.execute(
                "INSERT OR IGNORE INTO content_links (source_type, source_id, target_type, target_id) VALUES (?, ?, ?, ?)",
                ("hot_topic", hid, "concept", c["id"]),
            )
            link_count += 1

conn.commit()

# 统计
print(f"\n建立关联: {link_count} 条")
r = conn.execute("SELECT COUNT(*) FROM content_links").fetchone()[0]
r2 = conn.execute("SELECT COUNT(*) FROM hot_topic_concepts").fetchone()[0]
print(f"content_links 总量: {r}")
print(f"hot_topic_concepts 总量: {r2}")

# 查看热点有哪些概念关联了
print("\n有概念关联的热点:")
rows = conn.execute("""
    SELECT ht.id, ht.title, GROUP_CONCAT(c.name) as cnames
    FROM hot_topics ht
    JOIN hot_topic_concepts htc ON htc.hot_topic_id = ht.id
    JOIN concepts c ON c.id = htc.concept_id
    GROUP BY ht.id
    LIMIT 10
""").fetchall()
for r in rows:
    print(f"  [{r['id']}] {r['title'][:40]} -> {r['cnames'][:40]}")

conn.close()
