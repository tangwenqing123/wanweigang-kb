"""API - 文章浏览与搜索"""
from fastapi import APIRouter, Query
from app import database as db

router = APIRouter(prefix="/api/articles", tags=["文章"])


@router.get("/")
def list_articles(page: int = 1, size: int = 20):
    """列出所有文章"""
    articles = db.get_all_articles()
    total = len(articles)
    start = (page - 1) * size
    end = start + size
    return {"total": total, "page": page, "size": size, "data": articles[start:end]}


@router.get("/search")
def search(q: str = Query(..., min_length=1)):
    """搜索文章（关键词全文搜索）"""
    results = db.search_articles(q)
    return {"query": q, "total": len(results), "data": results}


@router.get("/{article_id}")
def get_article(article_id: str):
    """获取文章详情"""
    article = db.get_article(article_id)
    if not article:
        return {"error": "文章不存在"}
    return {"data": article}
