"""万维钢知识共振系统 - FastAPI 主入口"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.routers import articles, graph, resonate, generation, hot_pipeline, links
from app.database import init_db

app = FastAPI(
    title="万维钢知识共振系统",
    version="0.1.0",
    description="731篇万维钢内容 → 热点共振 + 选题生成 + 知识图谱可视化",
)

# 挂载API路由
app.include_router(articles.router)
app.include_router(graph.router)
app.include_router(resonate.router)
app.include_router(generation.router)
app.include_router(hot_pipeline.router)
app.include_router(links.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api")
def api_info():
    return {
        "name": "万维钢知识共振系统",
        "version": "0.1.0",
        "endpoints": {
            "articles": "/api/articles",
            "search": "/api/articles/search?q=xxx",
            "graph": "/api/graph/",
            "graph_stats": "/api/graph/stats",
            "resonate": "POST /api/resonate",
            "topics": "POST /api/topics",
            "templates": "/api/generate/templates",
            "platforms": "/api/generate/platforms",
            "generate": "POST /api/generate/article",
            "hot_sources": "/api/hot/sources",
            "hot_topics": "/api/hot/topics",
            "hot_fetch": "POST /api/hot/fetch",
            "hot_analyze": "POST /api/hot/analyze",
            "hot_pipeline": "POST /api/hot/pipeline",
        },
        "data": {
            "articles": 0,
            "concepts": 0,
        },
        "llm": {
            "provider": "DeepSeek",
            "configured": False,
        },
    }


from fastapi.responses import RedirectResponse

# 挂载静态文件（前端展示台）
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


@app.get("/")
def root_redirect():
    """根路径重定向到展示台"""
    return RedirectResponse(url="/static/index.html")


@app.on_event("startup")
def startup():
    """启动时初始化数据库"""
    init_db()
