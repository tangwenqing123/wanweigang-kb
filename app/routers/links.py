"""API - 统一内容关联系统

把热点/选题/图谱/文章四层串起来。
任何内容都可以查到它关联的其他三层内容。
"""
from fastapi import APIRouter, Query
from app import database as db

router = APIRouter(prefix="/api/links", tags=["内容关联"])


@router.get("/{content_type}/{content_id}")
def get_links(content_type: str, content_id: int):
    """
    获取某个内容实体的所有关联
    content_type: hot_topic / topic_analysis / generated_article / concept / kb_article
    """
    connections = db.get_connections(content_type, content_id)

    # 也返回本体的摘要信息
    summary = None
    conn = db.get_db()
    try:
        if content_type == "hot_topic":
            row = conn.execute(
                "SELECT id, title, source_name, hot_score, category, is_analyzed FROM hot_topics WHERE id = ?",
                (content_id,),
            ).fetchone()
        elif content_type == "topic_analysis":
            row = conn.execute(
                "SELECT ta.*, ht.title as hot_topic_title FROM topic_analyses ta LEFT JOIN hot_topics ht ON ht.id = ta.hot_topic_id WHERE ta.id = ?",
                (content_id,),
            ).fetchone()
        elif content_type == "generated_article":
            row = conn.execute(
                "SELECT id, title, content_md, concepts_used, created_at FROM generated_articles WHERE id = ?",
                (content_id,),
            ).fetchone()
        elif content_type == "concept":
            row = conn.execute(
                "SELECT id, name, category, article_count FROM concepts WHERE id = ?",
                (content_id,),
            ).fetchone()
        elif content_type == "kb_article":
            row = conn.execute(
                "SELECT id, title, source, tags FROM articles WHERE id = ?",
                (content_id,),
            ).fetchone()
        if row:
            summary = dict(row)
            if "concepts_used" in summary and isinstance(summary["concepts_used"], str):
                summary["concepts_used"] = __import__("json").loads(summary["concepts_used"])
            if "tags" in summary and isinstance(summary["tags"], str):
                summary["tags"] = __import__("json").loads(summary["tags"])
    finally:
        conn.close()

    return {
        "content_type": content_type,
        "content_id": content_id,
        "summary": summary,
        "connections": connections,
    }
