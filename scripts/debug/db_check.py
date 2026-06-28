"""数据库完整性检查"""
import sqlite3, json

conn = sqlite3.connect("data/wankb.db")

# 列出所有表
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
print("数据库表:")
for t in tables:
    tname = t[0]
    cnt = conn.execute("SELECT COUNT(*) FROM [" + tname + "]").fetchone()[0]
    print(f"  {tname:25s} {cnt} 行")

# 文章完整性
bad = conn.execute("SELECT COUNT(*) FROM articles WHERE content IS NULL OR content=''").fetchone()[0]
print(f"\n文章空内容: {bad}")

# 外键完整性 - 文章概念关联
orphan_ac = conn.execute("""
    SELECT COUNT(*) FROM article_concepts ac
    LEFT JOIN articles a ON a.id = ac.article_id
    WHERE a.id IS NULL
""").fetchone()[0]
print(f"文章概念关联孤儿: {orphan_ac}")

# 外键完整性 - 概念
orphan_c = conn.execute("""
    SELECT COUNT(*) FROM article_concepts ac
    LEFT JOIN concepts c ON c.id = ac.concept_id
    WHERE c.id IS NULL
""").fetchone()[0]
print(f"概念孤儿: {orphan_c}")

# 内容关联有效性
link_total = conn.execute("SELECT COUNT(*) FROM content_links").fetchone()[0]
print(f"\n内容关联总量: {link_total}")

# 图谱节点
nodes = conn.execute("""
    SELECT c.id, c.name, COUNT(ac.article_id) as cnt
    FROM concepts c
    JOIN article_concepts ac ON ac.concept_id = c.id
    GROUP BY c.id
    HAVING cnt >= 2
""").fetchall()
print(f"图谱有效节点 (>=2篇文章): {len(nodes)}")

# 热门概念
print("\nTop 10 概念:")
top = conn.execute("""
    SELECT c.name, c.category, COUNT(ac.article_id) as cnt
    FROM concepts c
    JOIN article_concepts ac ON ac.concept_id = c.id
    GROUP BY c.id
    ORDER BY cnt DESC LIMIT 10
""").fetchall()
for r in top:
    print(f"  {r[0]:12s} ({r[1]:10s}) {r[2]} 篇")

# 热点分析状态
for status in ["pending", "analyzed_pending"]:
    pending = conn.execute("SELECT COUNT(*) FROM hot_topics WHERE is_analyzed = 0").fetchone()[0]
    analyzed = conn.execute("SELECT COUNT(*) FROM hot_topics WHERE is_analyzed = 1").fetchone()[0]
print(f"\n热点: 总{conn.execute('SELECT COUNT(*) FROM hot_topics').fetchone()[0]}, "
      f"待分析{pending}, 已分析{analyzed}")

conn.close()
print("\n数据库检查完成")
