"""检查数据库中的关联"""
import sqlite3
conn = sqlite3.connect("data/wankb.db")

# 最新热点
rows = conn.execute("SELECT id, title FROM hot_topics ORDER BY id DESC LIMIT 5").fetchall()
for row in rows:
    lid = row[0]
    ht = conn.execute("SELECT COUNT(*) FROM hot_topic_concepts WHERE hot_topic_id = ?", (lid,)).fetchone()[0]
    cl = conn.execute("SELECT COUNT(*) FROM content_links WHERE source_type = 'hot_topic' AND source_id = ?", (lid,)).fetchone()[0]
    title = row[1][:35]
    print(f"id={lid}: {title}  concepts={ht}  links={cl}")

conn.close()
