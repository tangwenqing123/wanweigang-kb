"""
API - 文章生成 + 多平台适配
使用 DeepSeek LLM 按模板生成文章，再按平台风格适配
"""
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app import database as db
from app.templates import TEMPLATES, get_template, get_platform_template_map
from app.llm_service import get_llm
from app.platform_adapter import adapt_for_platform, get_platforms, PLATFORM_CONFIG

router = APIRouter(prefix="/api/generate", tags=["文章生成"])


class GenerateRequest(BaseModel):
    hot_topic: str
    template_id: str  # 模板ID
    target_platforms: list[str] = []  # 目标平台列表


class PublishRequest(BaseModel):
    article_id: int
    platforms: list[str]  # 要发布到的平台


@router.get("/templates")
def list_templates():
    """列出所有文章模板"""
    return {
        "templates": [
            {
                "id": t["id"],
                "name": t["name"],
                "emoji": t["emoji"],
                "description": t["description"],
                "platforms": t["platforms"],
                "word_count": t["word_count"],
            }
            for t in TEMPLATES
        ]
    }


@router.get("/platforms")
def list_platforms():
    """列出所有支持的发布平台"""
    return {
        "platforms": get_platforms(),
        "template_map": get_platform_template_map(),
        "configs": {k: v for k, v in PLATFORM_CONFIG.items()},
    }


@router.post("/article")
def generate_article(req: GenerateRequest):
    """
    按模板生成文章 + 各平台适配版本
    搜索策略：SQLite关键词 + RAGFlow向量 混合搜索
    """
    # 1. 获取模板
    template = get_template(req.template_id)
    if not template:
        raise HTTPException(status_code=404, detail=f"模板不存在: {req.template_id}")

    # 2. 混合搜索：SQLite关键词 + RAGFlow向量
    from app.routers.resonate import _split_keywords
    words = _split_keywords(req.hot_topic)
    if not words:
        words = [req.hot_topic]

    all_articles = []
    seen_ids = set()

    # 2a. 本地关键词搜索
    for w in words:
        for r in db.search_articles(w, limit=3):
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                full = db.get_article(r["id"])
                if full:
                    full["_match_type"] = "keyword"
                    all_articles.append(full)

    # 2b. RAGFlow 向量语义搜索
    ragflow_articles = []
    try:
        from app.ragflow_client import get_client as get_ragflow
        client = get_ragflow()
        dataset_id = client.get_or_create_dataset("万维钢知识库")
        if dataset_id:
            vector_results = client.search(
                req.hot_topic, dataset_id, top_k=5,
                similarity_threshold=0.2,
                vector_similarity_weight=0.5,
            )
            for vr in vector_results:
                # 从文档名中提取文章ID（格式: wwg001_title.md）
                doc_name = vr.get("document", "")
                article_id = doc_name.replace(".md", "")
                if article_id and article_id not in seen_ids:
                    seen_ids.add(article_id)
                    full = db.get_article(article_id)
                    if full:
                        full["_match_type"] = "vector"
                        full["_similarity"] = vr.get("similarity", 0)
                        ragflow_articles.append(full)
    except Exception as e:
        pass  # RAGFlow不可用时降级为纯关键词搜索

    # 合并：关键词结果在前，向量结果补充在后
    source_articles = all_articles[:5]
    for ra in ragflow_articles:
        if len(source_articles) < 8:
            source_articles.append(ra)
    source_articles = source_articles[:8]

    # 3. 提取相关概念
    concept_names = []
    if source_articles:
        a_ids = [a["id"] for a in source_articles]
        conn = db.get_db()
        placeholders = ",".join("?" for _ in a_ids)
        rows = conn.execute(
            f"""SELECT DISTINCT c.name FROM concepts c
               JOIN article_concepts ac ON ac.concept_id = c.id
               WHERE ac.article_id IN ({placeholders})""",
            a_ids,
        ).fetchall()
        conn.close()
        concept_names = [r["name"] for r in rows][:8]

    # 4. 调用 LLM 生成
    llm = get_llm()

    if not llm.is_available:
        # 没有配置 API Key，返回预览
        return _generate_preview(req, template, source_articles, concept_names)

    # 填充模板
    article_titles_text = "\n".join(
        [f"- {a['title']} ({a.get('source', '')})" for a in source_articles]
    ) if source_articles else "（知识库中暂无直接匹配）"

    concepts_text = "、".join(concept_names[:6]) if concept_names else "（等待知识库概念提取）"

    system_prompt = """你是一位用科学思维解读世界的写作者，风格融合了万维钢的智识深度和通俗表达的亲和力。
你的特点是：
1. 擅长把复杂概念讲得通俗易懂
2. 习惯从反常识角度切入
3. 每个观点都有论据支撑
4. 文章结构清晰，有"工具箱感"
5. 不说教，像和一个聪明朋友聊天"""

    user_prompt = template["prompt_template"].format(
        hot_topic=req.hot_topic,
        concepts=concepts_text,
        article_titles=article_titles_text,
    )

    generated_content = llm.chat(system_prompt, user_prompt, temperature=0.7, max_tokens=4096)

    # 5. 为各平台生成适配版本
    platform_versions = {}
    for platform in req.target_platforms:
        adapted = adapt_for_platform(generated_content, platform, req.hot_topic)
        platform_versions[platform] = adapted

    # 6. 存数据库
    article_id = db.save_article(
        topic_id=0,
        title=f"{template['emoji']} {req.hot_topic} — {template['name']}",
        content_md=generated_content,
        concepts_used=concept_names[:6],
    )

    return {
        "article_id": article_id,
        "template": {"id": template["id"], "name": template["name"]},
        "hot_topic": req.hot_topic,
        "source_articles": [
            {
                "id": a["id"],
                "title": a.get("title", ""),
                "match_type": a.get("_match_type", "keyword"),
                "similarity": a.get("_similarity"),
            }
            for a in source_articles
        ],
        "search_method": {
            "keyword_count": len(all_articles),
            "vector_count": len(ragflow_articles),
            "ragflow_enabled": len(ragflow_articles) > 0,
        },
        "concepts_used": concept_names[:6],
        "content": generated_content,
        "platform_versions": platform_versions,
        "note": "需要配置 DEEPSEEK_API_KEY 才能使用AI生成" if not llm.is_available else (
            f"混合搜索: 关键词{len(all_articles)}篇 + 向量{len(ragflow_articles)}篇"
        ),
    }


def _generate_preview(req: GenerateRequest, template: dict, articles: list, concepts: list) -> dict:
    """没有 API Key 时，生成预览"""
    source_text = "\n".join([f"- {a['title']}" for a in articles[:3]]) if articles else "无"
    concepts_text = "、".join(concepts[:5]) if concepts else "无"

    preview = f"""# {template['emoji']} {req.hot_topic} — {template['name']}

> ⚠️ 请先在 .env 中配置 DEEPSEEK_API_KEY 后使用AI生成

**关联知识：**
{source_text}

**核心概念：** {concepts_text}

**使用模板：** {template['name']}（{template['description']}）
**预计字数：** {template['word_count']}
**适配平台：** {'、'.join(template['platforms'])}

---

配置方法：
1. 复制 .env.example 为 .env
2. 填入你的 DeepSeek API Key
3. 刷新页面重新生成"""

    return {
        "article_id": 0,
        "template": {"id": template["id"], "name": template["name"]},
        "hot_topic": req.hot_topic,
        "source_articles": [a["id"] for a in articles[:5]],
        "concepts_used": concepts[:6],
        "content": preview,
        "platform_versions": {},
        "note": "请先配置 DEEPSEEK_API_KEY",
    }


@router.get("/history")
def get_generation_history():
    """查看生成历史"""
    history = db.get_history(limit=20)
    return {"total": len(history), "data": history}
