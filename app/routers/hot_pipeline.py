"""API - 热点监控管线"""
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app import database as db
from app.hot_sources import SOURCES, get_editorial_recommendation
from app.hot_crawler import fetch_all_sources, save_to_db, auto_analyze_topics, score_hot_topic
from app.llm_service import get_llm

router = APIRouter(prefix="/api/hot", tags=["热点监控"])


@router.get("/sources")
def list_sources():
    """列出所有热点源（编辑精选）"""
    return {
        "sources": [
            {
                "name": s.name,
                "url": s.url,
                "type": s.source_type,
                "category": s.category,
                "editor_note": s.editor_note,
                "priority": s.priority,
            }
            for s in SOURCES
        ],
        "editorial_recommendation": get_editorial_recommendation(),
    }


@router.get("/stats")
def get_stats():
    """热点统计"""
    return db.get_hot_topic_stats()


@router.get("/topics")
def list_topics(limit: int = 50, min_score: float = 0):
    """获取热点列表"""
    topics = db.get_recent_hot_topics(limit=limit, min_score=min_score)
    # 按源分类统计
    source_stats = {}
    for t in topics:
        src = t.get("source_name", "未知")
        source_stats[src] = source_stats.get(src, 0) + 1
    return {
        "total": len(topics),
        "source_stats": source_stats,
        "data": topics,
    }


@router.post("/fetch")
def trigger_fetch():
    """触发一次抓取"""
    try:
        topics = fetch_all_sources()
        saved = save_to_db(topics)
        stats = db.get_hot_topic_stats()
        return {
            "message": f"抓取完成",
            "total_fetched": len(topics),
            "saved": saved,
            "highlights": [
                {"title": t["title"][:60], "score": t["hot_score"], "source": t["source_name"]}
                for t in topics[:10]
            ],
            "stats": stats,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze")
def trigger_analyze():
    """分析待处理的热点"""
    try:
        analyzed = auto_analyze_topics()
        stats = db.get_hot_topic_stats()
        return {"message": f"分析完成", "analyzed": analyzed, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/pipeline")
def trigger_full_pipeline():
    """执行完整管线：抓取 + 分析"""
    from app.hot_crawler import run_pipeline
    try:
        run_pipeline(fetch=True, analyze=True)
        stats = db.get_hot_topic_stats()
        return {"message": "管线执行完成", "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import")
def import_hot_topics(data: dict):
    """
    从外部导入热点（用于AI web_search注入）
    请求体格式：
    {
        "source": "知乎热榜",
        "source_type": "domestic",
        "topics": [
            {"title": "...", "url": "...", "summary": "...", "score": 7.5},
        ]
    }
    """
    from app.hot_crawler import score_hot_topic, classify_topic
    source_name = data.get("source", "AI注入")
    source_type = data.get("source_type", "domestic")
    topics = data.get("topics", [])

    # 确保源存在
    db.add_hot_source(source_name, "", source_type, "综合")
    sources = {s["name"]: s["id"] for s in db.list_hot_sources()}
    source_id = sources.get(source_name, 1)

    saved = 0
    for t in topics:
        title = t.get("title", "").strip()
        if not title or len(title) < 6:
            continue
        score = t.get("score", 0) or score_hot_topic(title, t.get("summary", ""))
        category = t.get("category", "") or classify_topic(title, t.get("summary", ""))
        try:
            db.save_hot_topic(
                source_id=source_id,
                source_name=source_name,
                title=title,
                url=t.get("url", ""),
                summary=t.get("summary", "")[:500],
                hot_score=round(score, 1),
                category=category,
            )
            saved += 1
        except Exception:
            pass

    return {"message": f"从 {source_name} 导入 {saved} 条热点", "saved": saved}


@router.get("/pending")
def get_pending():
    """获取待分析的热点"""
    pending = db.get_pending_analyses()
    return {"total": len(pending), "data": pending}


@router.get("/{hot_id}/concepts")
def get_hot_concepts(hot_id: int):
    """获取热点关联的概念"""
    concepts = db.get_hot_topic_concepts(hot_id)
    return {"hot_id": hot_id, "total": len(concepts), "data": concepts}
