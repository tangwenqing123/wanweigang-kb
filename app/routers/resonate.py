"""API - 热点共振 + 选题生成 + 文章生成

当前版本：基于关键词匹配+数据库查询的本地方案。
后续可接入LLM API做智能生成。
"""
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app import database as db
from app.ragflow_client import get_client as get_ragflow

router = APIRouter(prefix="/api", tags=["共振与生成"])


class ResonateRequest(BaseModel):
    hot_topic: str
    use_ragflow: bool = False


class GenerateTopicRequest(BaseModel):
    hot_topic: str
    source_article_ids: list[str]


class WriteArticleRequest(BaseModel):
    hot_topic: str
    topic_title: str
    topic_reason: str
    source_article_ids: list[str]


def _split_keywords(text: str) -> list[str]:
    """把热点话题拆成可搜索的关键词"""
    import re
    keywords = []
    # 1. 先按空格/标点拆分
    parts = re.split(r'[\s,，。、；;:：！!？?/\\（）()（）【】\[\]]+', text)
    for p in parts:
        if not p:
            continue
        # 2. 对混合中英文的如"AI替代人类"，拆成英文+中文两部分
        # 找到英文/数字和中文的边界
        segments = re.findall(r'[a-zA-Z0-9_]+|[\u4e00-\u9fff]+', p)
        for seg in segments:
            seg = seg.strip()
            if len(seg) >= 2 or (len(seg) == 2 and seg.isascii() and seg.isalpha()):
                keywords.append(seg)
    # 去重
    seen = set()
    unique = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            unique.append(k)
    return unique


@router.post("/resonate")
def resonate(req: ResonateRequest):
    """
    热点共振：输入热点，找到知识库中最相关的文章
    """
    hot = req.hot_topic
    words = _split_keywords(hot)
    if not words:
        words = [hot]

    # 先用完整短语搜，再分别搜每个词
    all_results = db.search_articles(hot, limit=5)
    seen_ids = {r["id"] for r in all_results}
    for w in words:
        for r in db.search_articles(w, limit=5):
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                all_results.append(r)
    
    # 按匹配度排序：匹配词越多越靠前
    def score(item):
        title = item.get("title", "")
        tags_str = " ".join(item.get("tags", []))
        full_text = title + " " + tags_str
        return sum(2 if w in title else 1 if w in tags_str else 0 for w in words)
    all_results.sort(key=score, reverse=True)
    
    local_results = all_results[:15]

    # 方案B: RAGFlow语义搜索（可选）
    ragflow_results = []
    if req.use_ragflow:
        try:
            client = get_ragflow()
            dataset_id = client.get_or_create_dataset("万维钢知识库")
            if dataset_id:
                ragflow_results = client.search(hot, dataset_id, top_k=5)
        except Exception as e:
            try:
                print(f"  ⚠️ RAGFlow搜索失败: {e}")
            except UnicodeEncodeError:
                print(f"  [WARN] RAGFlow搜索失败: {e}")

    # 合并结果去重
    seen_ids = set()
    combined = []

    for r in local_results:
        if r["id"] not in seen_ids:
            seen_ids.add(r["id"])
            combined.append({
                "id": r["id"],
                "title": r["title"],
                "source": r.get("source", ""),
                "tags": r.get("tags", []),
                "match_type": "keyword",
            })

    for r in ragflow_results:
        doc_name = r.get("document", "").replace(".md", "")
        if doc_name not in seen_ids:
            seen_ids.add(doc_name)
            combined.append({
                "id": doc_name,
                "title": doc_name.split(" ", 1)[-1] if " " in doc_name else doc_name,
                "source": "",
                "tags": [],
                "match_type": "vector",
                "similarity": r.get("similarity", 0),
                "snippet": r.get("content", "")[:200],
            })

    return {
        "hot_topic": hot,
        "total": len(combined),
        "articles": combined[:8],
    }


@router.post("/topics")
def generate_topics(req: GenerateTopicRequest):
    """
    选题生成：基于热点和关联文章，生成3个选题
    当前版本：基于模板的本地版本，后续接入LLM
    """
    hot = req.hot_topic

    # 获取关联文章的详情
    articles_detail = []
    for aid in req.source_article_ids[:5]:
        article = db.get_article(aid)
        if article:
            articles_detail.append(article)

    if not articles_detail:
        # 如果没有指定文章，自动搜索
        results = db.search_articles(hot, limit=5)
        for r in results:
            article = db.get_article(r["id"])
            if article:
                articles_detail.append(article)

    # 提取文章中的概念
    from collections import Counter
    all_tags = Counter()
    all_concepts = set()
    for a in articles_detail:
        for tag in a.get("tags", []):
            all_tags[tag] += 1
    conn = db.get_db()
    article_id_list = [a["id"] for a in articles_detail]
    placeholders = ",".join("?" for _ in article_id_list)
    concept_rows = conn.execute(
        f"""SELECT DISTINCT c.name FROM concepts c
           JOIN article_concepts ac ON ac.concept_id = c.id
           WHERE ac.article_id IN ({placeholders})""",
        article_id_list,
    ).fetchall()
    conn.close()
    for r in concept_rows:
        all_concepts.add(r["name"])

    main_tags = [t for t, _ in all_tags.most_common(3)]
    main_concepts = list(all_concepts)[:8]

    # 生成3个选题
    angle_a = f"用{main_tags[0] if main_tags else '科学'}视角看{hot}：{main_concepts[0] if main_concepts else '新认知'}"
    angle_b = f"{hot}背后的{main_concepts[1] if len(main_concepts) > 1 else '思维'}原理"
    angle_c = f"反常识：{hot}≠{main_concepts[2] if len(main_concepts) > 2 else '你以为的'}，万维钢教你怎么想"

    topics = [
        {
            "title": angle_a,
            "reason": f"利用万维钢的{main_tags[0] if main_tags else '思维'}框架，从高阶视角把{hot}拆解为可理解的规律",
            "concepts": main_concepts[:3],
            "articles": [a["id"] for a in articles_detail[:3]],
        },
        {
            "title": angle_b,
            "reason": f"揭示{hot}背后隐藏的底层机制——这是万维钢一贯的'表面现象→深层原理'分析路径",
            "concepts": main_concepts[1:4] if len(main_concepts) > 3 else main_concepts,
            "articles": [a["id"] for a in articles_detail[1:4]] if len(articles_detail) > 3 else [a["id"] for a in articles_detail],
        },
        {
            "title": angle_c,
            "reason": "用反常识观点制造认知冲击——这是万维钢的招牌写法：打破直觉，用科学事实重建认知",
            "concepts": main_concepts[2:5] if len(main_concepts) > 4 else main_concepts,
            "articles": [a["id"] for a in articles_detail[2:5]] if len(articles_detail) > 4 else [a["id"] for a in articles_detail],
        },
    ]

    # 存数据库
    topic_id = db.save_topics(hot, topics, [a["id"] for a in articles_detail])

    return {"topic_id": topic_id, "hot_topic": hot, "topics": topics}
