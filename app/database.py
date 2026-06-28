"""
万维钢知识共振系统 - 数据库层
SQLite: 文章、概念、图谱关系、生成记录
"""
import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "wankb.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS articles (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    tags TEXT DEFAULT '[]',
    char_count INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT DEFAULT '',
    category TEXT DEFAULT '',
    article_count INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS article_concepts (
    article_id TEXT NOT NULL,
    concept_id INTEGER NOT NULL,
    relevance REAL DEFAULT 0.5,
    PRIMARY KEY (article_id, concept_id),
    FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE,
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concept_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_concept_id INTEGER NOT NULL,
    target_concept_id INTEGER NOT NULL,
    relation_type TEXT DEFAULT 'related',
    weight REAL DEFAULT 1.0,
    FOREIGN KEY (source_concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    FOREIGN KEY (target_concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    UNIQUE(source_concept_id, target_concept_id, relation_type)
);

CREATE TABLE IF NOT EXISTS generated_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hot_topic TEXT NOT NULL,
    topics_json TEXT NOT NULL,
    source_articles TEXT DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS generated_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER,
    title TEXT NOT NULL,
    content_md TEXT NOT NULL,
    concepts_used TEXT DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (topic_id) REFERENCES generated_topics(id)
);

-- 热点抓取相关的表
CREATE TABLE IF NOT EXISTS hot_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    url TEXT NOT NULL,
    type TEXT DEFAULT 'domestic',
    category TEXT DEFAULT '',
    enabled INTEGER DEFAULT 1,
    fetch_interval INTEGER DEFAULT 3600,
    last_fetched TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS hot_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER,
    source_name TEXT DEFAULT '',
    title TEXT NOT NULL,
    url TEXT DEFAULT '',
    summary TEXT DEFAULT '',
    hot_score REAL DEFAULT 0,
    category TEXT DEFAULT '',
    is_analyzed INTEGER DEFAULT 0,
    topics_json TEXT DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (source_id) REFERENCES hot_sources(id)
);

CREATE TABLE IF NOT EXISTS topic_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hot_topic_id INTEGER NOT NULL,
    angle_title TEXT NOT NULL,
    angle_reason TEXT DEFAULT '',
    concepts_used TEXT DEFAULT '[]',
    status TEXT DEFAULT 'pending',
    article_content TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (hot_topic_id) REFERENCES hot_topics(id)
);

-- 内容关联桥：任意两个内容实体间的连接
CREATE TABLE IF NOT EXISTS content_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_id INTEGER NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER NOT NULL,
    link_type TEXT DEFAULT 'related',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(source_type, source_id, target_type, target_id, link_type)
);

-- 文章平台版本
CREATE TABLE IF NOT EXISTS article_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    content_md TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (article_id) REFERENCES generated_articles(id),
    UNIQUE(article_id, platform)
);

-- 热点→概念关联
CREATE TABLE IF NOT EXISTS hot_topic_concepts (
    hot_topic_id INTEGER NOT NULL,
    concept_id INTEGER NOT NULL,
    relevance REAL DEFAULT 0.5,
    PRIMARY KEY (hot_topic_id, concept_id),
    FOREIGN KEY (hot_topic_id) REFERENCES hot_topics(id),
    FOREIGN KEY (concept_id) REFERENCES concepts(id)
);
"""


def get_db() -> sqlite3.Connection:
    """获取数据库连接"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


from contextlib import contextmanager


@contextmanager
def db_connection():
    """数据库连接上下文管理器，确保连接正确关闭"""
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """初始化数据库表"""
    conn = get_db()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()
    # 使用安全编码输出，避免 Windows GBK 终端报错
    try:
        print(f"✅ 数据库初始化完成: {DB_PATH}")
    except UnicodeEncodeError:
        print(f"[OK] 数据库初始化完成: {DB_PATH}")


# ===== Articles =====

def insert_article(conn, article: dict) -> bool:
    """插入一篇文章，已存在则跳过"""
    try:
        conn.execute(
            """INSERT OR IGNORE INTO articles (id, title, content, source, tags, char_count)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (article["id"], article["title"], article["content"],
             article.get("source", ""), json.dumps(article.get("tags", []), ensure_ascii=False),
             article.get("char_count", 0)),
        )
        return conn.total_changes > 0
    except Exception as e:
        try:
            print(f"  ⚠️ 插入失败 {article.get('id')}: {e}")
        except UnicodeEncodeError:
            print(f"  [WARN] 插入失败 {article.get('id')}: {e}")
        return False


def get_article(article_id: str) -> dict | None:
    with db_connection() as conn:
        row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if row:
        d = dict(row)
        d["tags"] = json.loads(d["tags"])
        return d
    return None


def search_articles(keyword: str, limit: int = 20) -> list[dict]:
    """关键词全文搜索"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT id, title, source, tags, char_count
               FROM articles
               WHERE title LIKE ? OR content LIKE ?
               LIMIT ?""",
            (f"%{keyword}%", f"%{keyword}%", limit),
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d["tags"] = json.loads(d["tags"])
        results.append(d)
    return results


def get_all_articles() -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute("SELECT id, title, source, tags, char_count FROM articles").fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d["tags"] = json.loads(d["tags"])
        results.append(d)
    return results


def get_article_count() -> int:
    with db_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    return count


# ===== Concepts =====

def get_or_create_concept(conn, name: str, category: str = "", description: str = "") -> int:
    """获取或创建概念，返回concept_id"""
    row = conn.execute("SELECT id FROM concepts WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    conn.execute(
        "INSERT INTO concepts (name, description, category) VALUES (?, ?, ?)",
        (name, description, category),
    )
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def count_concepts() -> int:
    with db_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM concepts").fetchone()[0]
    return count


def get_articles_by_concept(concept_name: str, limit: int = 10) -> list[dict]:
    """获取关联了某概念的文章列表"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT a.id, a.title, a.source, a.tags, a.char_count
               FROM articles a
               JOIN article_concepts ac ON ac.article_id = a.id
               JOIN concepts c ON c.id = ac.concept_id
               WHERE c.name = ?
               LIMIT ?""",
            (concept_name, limit),
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d["tags"] = json.loads(d["tags"])
        results.append(d)
    return results


def get_all_concepts() -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM article_concepts ac WHERE ac.concept_id = c.id) as article_count
               FROM concepts c
               ORDER BY article_count DESC"""
        ).fetchall()
    return [dict(r) for r in rows]


# ===== Relations =====

def add_relation(conn, source: str, target: str, rel_type: str = "related", weight: float = 1.0):
    """添加概念之间的关系"""
    s_row = conn.execute("SELECT id FROM concepts WHERE name = ?", (source,)).fetchone()
    t_row = conn.execute("SELECT id FROM concepts WHERE name = ?", (target,)).fetchone()
    if not s_row or not t_row:
        return
    try:
        conn.execute(
            """INSERT OR IGNORE INTO concept_relations (source_concept_id, target_concept_id, relation_type, weight)
               VALUES (?, ?, ?, ?)""",
            (s_row["id"], t_row["id"], rel_type, weight),
        )
    except Exception:
        pass


def get_graph_data() -> dict:
    """获取图谱数据，供前端渲染"""
    with db_connection() as conn:
        # 节点：只取有文章关联的概念
        nodes = conn.execute(
            """SELECT c.id, c.name, c.category,
                      COUNT(ac.article_id) as article_count
               FROM concepts c
               JOIN article_concepts ac ON ac.concept_id = c.id
               GROUP BY c.id
               HAVING article_count >= 2
               ORDER BY article_count DESC"""
        ).fetchall()

        node_ids = {n["id"] for n in nodes}

        # 边：只保留两端节点都在集合内的
        node_id_list = list(node_ids)
        if not node_id_list:
            edges = []
        else:
            placeholders = ",".join("?" for _ in node_id_list)
            edges = conn.execute(
                f"""SELECT cr.source_concept_id, cr.target_concept_id, cr.relation_type, cr.weight
                   FROM concept_relations cr
                   WHERE cr.source_concept_id IN ({placeholders})
                   AND cr.target_concept_id IN ({placeholders})
                   ORDER BY cr.weight DESC
                   LIMIT 500""",
                node_id_list + node_id_list,
            ).fetchall()

    return {
        "nodes": [
            {
                "id": n["id"],
                "name": n["name"],
                "category": n["category"],
                "article_count": n["article_count"],
            }
            for n in nodes
        ],
        "edges": [
            {
                "source": e["source_concept_id"],
                "target": e["target_concept_id"],
                "type": e["relation_type"],
                "weight": e["weight"],
            }
            for e in edges
        ],
    }


# ===== Generated Content =====

def save_topics(hot_topic: str, topics: list, source_articles: list) -> int:
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO generated_topics (hot_topic, topics_json, source_articles) VALUES (?, ?, ?)",
            (hot_topic, json.dumps(topics, ensure_ascii=False),
             json.dumps(source_articles, ensure_ascii=False)),
        )
        conn.commit()
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def save_article(topic_id: int = 0, title: str = "", content_md: str = "", concepts_used: list = None) -> int:
    """保存生成的文章"""
    if topic_id == 0:
        topic_id = None  # 可选关联
    if concepts_used is None:
        concepts_used = []
    with db_connection() as conn:
        conn.execute(
            "INSERT INTO generated_articles (topic_id, title, content_md, concepts_used) VALUES (?, ?, ?, ?)",
            (topic_id, title, content_md, json.dumps(concepts_used, ensure_ascii=False)),
        )
        conn.commit()
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


# ===== Hot Sources =====

def add_hot_source(name: str, url: str, stype: str = "domestic", category: str = "") -> bool:
    """添加热点源"""
    with db_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO hot_sources (name, url, type, category) VALUES (?, ?, ?, ?)",
            (name, url, stype, category),
        )
        conn.commit()
        return conn.total_changes > 0


def list_hot_sources() -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute("SELECT * FROM hot_sources ORDER BY type, name").fetchall()
    return [dict(r) for r in rows]


def update_source_fetch_time(source_id: int):
    with db_connection() as conn:
        conn.execute(
            "UPDATE hot_sources SET last_fetched = datetime('now', 'localtime') WHERE id = ?",
            (source_id,),
        )
        conn.commit()


# ===== Hot Topics =====

def save_hot_topic(source_id: int, source_name: str, title: str, url: str = "",
                   summary: str = "", hot_score: float = 0, category: str = "") -> int:
    """保存一条热点，自动关联概念"""
    with db_connection() as conn:
        existing = conn.execute(
            """SELECT id FROM hot_topics
               WHERE title = ? AND datetime(created_at) > datetime('now', '-1 day')""",
            (title,),
        ).fetchone()
        if existing:
            return existing["id"]
        conn.execute(
            """INSERT INTO hot_topics (source_id, source_name, title, url, summary, hot_score, category)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (source_id, source_name, title, url, summary, hot_score, category),
        )
        conn.commit()
        new_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        # 自动关联到概念
        concepts = conn.execute("SELECT id, name FROM concepts").fetchall()
        for c in concepts:
            if c["name"] in title or (summary and c["name"] in summary):
                conn.execute(
                    "INSERT OR IGNORE INTO hot_topic_concepts (hot_topic_id, concept_id) VALUES (?, ?)",
                    (new_id, c["id"]),
                )
                conn.execute(
                    """INSERT OR IGNORE INTO content_links (source_type, source_id, target_type, target_id)
                       VALUES (?, ?, ?, ?)""",
                    ("hot_topic", new_id, "concept", c["id"]),
                )
        conn.commit()
        return new_id


def get_recent_hot_topics(limit: int = 50, min_score: float = 0) -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT ht.*, hs.name as source_display
               FROM hot_topics ht
               LEFT JOIN hot_sources hs ON hs.id = ht.source_id
               WHERE ht.hot_score >= ?
               ORDER BY ht.created_at DESC, ht.hot_score DESC
               LIMIT ?""",
            (min_score, limit),
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("topics_json"):
            d["topics_json"] = json.loads(d["topics_json"]) if isinstance(d["topics_json"], str) else d["topics_json"]
        results.append(d)
    return results


def update_hot_topic_analysis(hot_topic_id: int, topics_json: list):
    with db_connection() as conn:
        conn.execute(
            "UPDATE hot_topics SET is_analyzed = 1, topics_json = ? WHERE id = ?",
            (json.dumps(topics_json, ensure_ascii=False), hot_topic_id),
        )
        conn.commit()


def save_topic_analysis(hot_topic_id: int, angle_title: str, angle_reason: str,
                         concepts_used: list) -> int:
    with db_connection() as conn:
        conn.execute(
            """INSERT INTO topic_analyses (hot_topic_id, angle_title, angle_reason, concepts_used)
               VALUES (?, ?, ?, ?)""",
            (hot_topic_id, angle_title, angle_reason,
             json.dumps(concepts_used, ensure_ascii=False)),
        )
        conn.commit()
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_pending_analyses() -> list[dict]:
    """获取待分析的热点（已抓取但未生成选题的）"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT * FROM hot_topics
               WHERE is_analyzed = 0
               ORDER BY hot_score DESC
               LIMIT 20""",
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("topics_json"):
            d["topics_json"] = json.loads(d["topics_json"]) if isinstance(d["topics_json"], str) else d["topics_json"]
        results.append(d)
    return results


def get_hot_topic_stats() -> dict:
    with db_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM hot_topics").fetchone()[0]
        analyzed = conn.execute("SELECT COUNT(*) FROM hot_topics WHERE is_analyzed = 1").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM hot_topics WHERE is_analyzed = 0").fetchone()[0]
    return {"total": total, "analyzed": analyzed, "pending": pending}


def get_history(limit: int = 20) -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT gt.id, gt.hot_topic, gt.topics_json, gt.created_at,
                      ga.title as article_title, ga.content_md
               FROM generated_topics gt
               LEFT JOIN generated_articles ga ON ga.topic_id = gt.id
               ORDER BY gt.created_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    results = []
    for r in rows:
        d = dict(r)
        d["topics_json"] = json.loads(d["topics_json"]) if d["topics_json"] else []
        results.append(d)
    return results


# ===== Content Links — 统一关联桥 =====

def add_content_link(source_type: str, source_id: int, target_type: str, target_id: int,
                     link_type: str = "related"):
    """在两种内容之间建立关联"""
    if not source_id or not target_id:
        return
    with db_connection() as conn:
        try:
            conn.execute(
                """INSERT OR IGNORE INTO content_links
                   (source_type, source_id, target_type, target_id, link_type)
                   VALUES (?, ?, ?, ?, ?)""",
                (source_type, source_id, target_type, target_id, link_type),
            )
            conn.commit()
        except Exception:
            pass


def get_connections(content_type: str, content_id: int) -> dict:
    """
    获取某个内容实体的所有关联，双向查询
    content_type: hot_topic / topic_analysis / generated_article / concept / article
    """
    with db_connection() as conn:
        result = {
            "hot_topics": [],
            "topic_analyses": [],
            "generated_articles": [],
            "concepts": [],
            "kb_articles": [],
        }

        # 双向查找所有关联
        links = conn.execute(
            """SELECT * FROM content_links
               WHERE (source_type = ? AND source_id = ?)
                  OR (target_type = ? AND target_id = ?)""",
            (content_type, content_id, content_type, content_id),
        ).fetchall()

        for link in links:
            # 确定哪端是目标
            if link["source_type"] == content_type and link["source_id"] == content_id:
                ttype, tid = link["target_type"], link["target_id"]
            else:
                ttype, tid = link["source_type"], link["source_id"]

            # 查目标详情
            if ttype == "hot_topic":
                row = conn.execute("SELECT id, title, source_name, hot_score, category FROM hot_topics WHERE id = ?", (tid,)).fetchone()
                if row:
                    result["hot_topics"].append(dict(row))
            elif ttype == "topic_analysis":
                row = conn.execute("SELECT id, angle_title, angle_reason, status FROM topic_analyses WHERE id = ?", (tid,)).fetchone()
                if row:
                    result["topic_analyses"].append(dict(row))
            elif ttype == "generated_article":
                row = conn.execute("SELECT id, title, content_md, concepts_used FROM generated_articles WHERE id = ?", (tid,)).fetchone()
                if row:
                    d = dict(row)
                    d["concepts_used"] = json.loads(d["concepts_used"]) if isinstance(d["concepts_used"], str) else []
                    result["generated_articles"].append(d)
            elif ttype == "concept":
                row = conn.execute("SELECT id, name, category, article_count FROM concepts WHERE id = ?", (tid,)).fetchone()
                if row:
                    result["concepts"].append(dict(row))
            elif ttype == "kb_article":
                row = conn.execute("SELECT id, title, source, tags FROM articles WHERE id = ?", (str(tid) if not isinstance(tid, str) else tid,)).fetchone()
                if row:
                    d = dict(row)
                    d["tags"] = json.loads(d["tags"]) if isinstance(d["tags"], str) else []
                    result["kb_articles"].append(d)

    return result


def auto_link_hot_topic_to_concepts(hot_topic_id: int, title: str):
    """热点话题创建后，自动关联到匹配的概念"""
    with db_connection() as conn:
        concepts = conn.execute(
            "SELECT id, name FROM concepts"
        ).fetchall()
        for c in concepts:
            if c["name"] in title:
                conn.execute(
                    "INSERT OR IGNORE INTO hot_topic_concepts (hot_topic_id, concept_id) VALUES (?, ?)",
                    (hot_topic_id, c["id"]),
                )
                add_content_link("hot_topic", hot_topic_id, "concept", c["id"])
        conn.commit()


def save_article_version(article_id: int, platform: str, content_md: str):
    """保存文章的平台版本"""
    with db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO article_versions (article_id, platform, content_md) VALUES (?, ?, ?)",
            (article_id, platform, content_md),
        )
        conn.commit()


def get_article_versions(article_id: int) -> list[dict]:
    with db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM article_versions WHERE article_id = ? ORDER BY platform",
            (article_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_concept(concept_id: int, name: str = None, category: str = None, description: str = None) -> bool:
    """更新概念名称/分类/描述"""
    with db_connection() as conn:
        fields = []
        params = []
        if name is not None:
            fields.append("name = ?")
            params.append(name)
        if category is not None:
            fields.append("category = ?")
            params.append(category)
        if description is not None:
            fields.append("description = ?")
            params.append(description)
        if not fields:
            return False
        params.append(concept_id)
        conn.execute(f"UPDATE concepts SET {', '.join(fields)} WHERE id = ?", params)
        conn.commit()
        return conn.total_changes > 0


def merge_concepts(source_id: int, target_id: int) -> dict:
    """将source_id概念合并到target_id，删除source"""
    with db_connection() as conn:
        # 转移文章关联
        conn.execute(
            """INSERT OR IGNORE INTO article_concepts (article_id, concept_id, relevance)
               SELECT ac.article_id, ?, ac.relevance FROM article_concepts ac
               WHERE ac.concept_id = ? AND ac.article_id NOT IN (
                   SELECT article_id FROM article_concepts WHERE concept_id = ?
               )""",
            (target_id, source_id, target_id),
        )
        # 转移关系
        conn.execute(
            """INSERT OR IGNORE INTO concept_relations (source_concept_id, target_concept_id, relation_type, weight)
               SELECT ?, target_concept_id, relation_type, weight FROM concept_relations WHERE source_concept_id = ?""",
            (target_id, source_id),
        )
        conn.execute(
            """INSERT OR IGNORE INTO concept_relations (source_concept_id, target_concept_id, relation_type, weight)
               SELECT source_concept_id, ?, relation_type, weight FROM concept_relations WHERE target_concept_id = ?""",
            (target_id, source_id),
        )
        # 清理所有引用该概念的表
        conn.execute("DELETE FROM concept_relations WHERE source_concept_id = ? OR target_concept_id = ?", (source_id, source_id))
        conn.execute("DELETE FROM article_concepts WHERE concept_id = ?", (source_id,))
        conn.execute("DELETE FROM content_links WHERE (source_type='concept' AND source_id=?) OR (target_type='concept' AND target_id=?)", (source_id, source_id))
        conn.execute("DELETE FROM hot_topic_concepts WHERE concept_id = ?", (source_id,))
        conn.execute("DELETE FROM concepts WHERE id = ?", (source_id,))
        conn.commit()
        return {"success": True, "merged_into": target_id}


def add_manual_relation(source_id: int, target_id: int, rel_type: str = "related", weight: float = 1.0):
    """手动添加概念间关系"""
    with db_connection() as conn:
        if source_id == target_id:
            return {"success": False, "error": "不能关联到自己"}
        conn.execute(
            """INSERT OR IGNORE INTO concept_relations (source_concept_id, target_concept_id, relation_type, weight)
               VALUES (?, ?, ?, ?)""",
            (source_id, target_id, rel_type, weight),
        )
        conn.commit()
        return {"success": True}


def remove_relation(source_id: int, target_id: int):
    """删除概念间关系"""
    with db_connection() as conn:
        conn.execute(
            "DELETE FROM concept_relations WHERE (source_concept_id=? AND target_concept_id=?) OR (source_concept_id=? AND target_concept_id=?)",
            (source_id, target_id, target_id, source_id),
        )
        conn.commit()


def search_concepts(query: str, limit: int = 20) -> list[dict]:
    """搜索概念"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT c.*, (SELECT COUNT(*) FROM article_concepts ac WHERE ac.concept_id = c.id) as article_count
               FROM concepts c
               WHERE c.name LIKE ? OR c.category LIKE ?
               ORDER BY article_count DESC
               LIMIT ?""",
            (f"%{query}%", f"%{query}%", limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_concept_relations_for_concept(concept_id: int) -> list[dict]:
    """获取某个概念的所有关联概念"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT cr.id as relation_id, cr.relation_type, cr.weight,
                      c.id as related_id, c.name, c.category
               FROM concept_relations cr
               JOIN concepts c ON (c.id = cr.target_concept_id OR c.id = cr.source_concept_id)
               WHERE (cr.source_concept_id=? OR cr.target_concept_id=?) AND c.id != ?
               ORDER BY cr.weight DESC""",
            (concept_id, concept_id, concept_id),
        ).fetchall()
    return [dict(r) for r in rows]


def get_hot_topic_concepts(hot_topic_id: int) -> list[dict]:
    """获取热点关联的概念"""
    with db_connection() as conn:
        rows = conn.execute(
            """SELECT c.id, c.name, c.category
               FROM hot_topic_concepts htc
               JOIN concepts c ON c.id = htc.concept_id
               WHERE htc.hot_topic_id = ?
               ORDER BY htc.relevance DESC""",
            (hot_topic_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def rebuild_article_count(concept_id: int = None):
    """重建概念的article_count"""
    with db_connection() as conn:
        if concept_id:
            count = conn.execute("SELECT COUNT(*) FROM article_concepts WHERE concept_id = ?", (concept_id,)).fetchone()[0]
            conn.execute("UPDATE concepts SET article_count = ? WHERE id = ?", (count, concept_id))
        else:
            conn.execute(
                """UPDATE concepts SET article_count = (
                    SELECT COUNT(*) FROM article_concepts WHERE concept_id = concepts.id
                )"""
            )
        conn.commit()
