"""API - 知识图谱"""
import time
import hashlib
import tempfile
import re
from pathlib import Path
from fastapi import APIRouter, UploadFile, File
from app import database as db
from app.concept_extractor import match_known_concepts, extract_keywords

router = APIRouter(prefix="/api/graph", tags=["知识图谱"])


@router.get("/")
def get_graph():
    """获取图谱数据（节点+边），供D3.js渲染"""
    graph = db.get_graph_data()
    return graph


@router.get("/concepts")
def list_concepts():
    """列出所有概念"""
    concepts = db.get_all_concepts()
    return {"total": len(concepts), "data": concepts}


@router.get("/concept/articles")
def concept_articles(name: str = ""):
    """获取概念关联的文章"""
    if not name:
        return {"error": "请指定概念名称"}
    articles = db.get_articles_by_concept(name, limit=15)
    return {"concept": name, "total": len(articles), "articles": articles}


@router.post("/extract-concepts")
def extract_from_text(data: dict = None):
    """从任意文本中提取概念（导入内容提取功能）"""
    if data is None:
        data = {}
    text = data.get("text", "")
    if not text:
        return {"error": "请提供文本内容"}

    # 1. 匹配万维钢已知概念
    known = match_known_concepts(text)
    known_concepts = [{"name": name, "category": cat} for name, cat in known]

    # 2. jieba TF-IDF关键词
    keywords = extract_keywords(text, top_k=20)
    keyword_results = [
        {"name": name, "weight": round(weight, 3)}
        for name, weight in keywords
        if weight >= 0.05
    ]

    # 3. 去重：已知概念不重复出现在关键词中
    known_names = {c["name"] for c in known_concepts}
    extra_keywords = [k for k in keyword_results if k["name"] not in known_names]

    return {
        "known_concepts": known_concepts,
        "keyword_concepts": extra_keywords[:15],
        "total": len(known_concepts) + len(extra_keywords[:15]),
    }


@router.post("/import-article")
def import_article(data: dict = None):
    """导入文章并关联到已提取的概念"""
    if data is None:
        data = {}
    title = data.get("title", "")
    content = data.get("content", "")
    source = data.get("source", "手动导入")
    concept_names = data.get("concepts", [])

    if not content:
        return {"error": "请提供文章内容"}

    # 生成唯一ID
    content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
    article_id = f"import_{int(time.time())}_{content_hash}"

    conn = db.get_db()
    try:
        db.insert_article(conn, {
            "id": article_id,
            "title": title or f"导入内容 #{time.strftime('%m%d-%H%M')}",
            "content": content,
            "source": source,
            "tags": concept_names,
            "char_count": len(content),
        })
        conn.commit()

        # 关联到每个概念
        for cname in concept_names:
            cid = db.get_or_create_concept(conn, cname)
            if cid:
                conn.execute(
                    "INSERT OR IGNORE INTO article_concepts (article_id, concept_id, relevance) VALUES (?, ?, ?)",
                    (article_id, cid, 1.0),
                )
        conn.commit()

        return {
            "success": True,
            "article_id": article_id,
            "title": title or f"导入内容 #{time.strftime('%m%d-%H%M')}",
        }
    finally:
        conn.close()


@router.get("/concept/search")
def search_concepts_api(q: str = ""):
    """搜索概念（模糊匹配名称/分类）"""
    if not q:
        return {"total": 0, "data": []}
    results = db.search_concepts(q)
    return {"total": len(results), "data": results}


@router.get("/concept/{concept_id}/related")
def get_related_concepts(concept_id: int):
    """获取某个概念的直接关联"""
    relations = db.get_concept_relations_for_concept(concept_id)
    return {"concept_id": concept_id, "total": len(relations), "data": relations}


@router.put("/concept/{concept_id}")
def update_concept_api(concept_id: int, data: dict = None):
    """更新概念名称/分类"""
    if data is None:
        data = {}
    name = data.get("name")
    category = data.get("category")
    db.update_concept(concept_id, name=name, category=category)
    return {"success": True}


@router.delete("/concept/{concept_id}")
def delete_concept_api(concept_id: int):
    """删除概念"""
    conn = db.get_db()
    try:
        conn.execute("DELETE FROM concept_relations WHERE source_concept_id=? OR target_concept_id=?", (concept_id, concept_id))
        conn.execute("DELETE FROM article_concepts WHERE concept_id=?", (concept_id,))
        conn.execute("DELETE FROM concepts WHERE id=?", (concept_id,))
        conn.commit()
    finally:
        conn.close()
    return {"success": True}


@router.post("/merge-concepts")
def merge_concepts_api(data: dict = None):
    """合并两个概念"""
    if data is None:
        data = {}
    source = data.get("source_id")
    target = data.get("target_id")
    if not source or not target:
        return {"error": "需要source_id和target_id"}
    result = db.merge_concepts(source, target)
    return result


@router.post("/relations")
def add_relation_api(data: dict = None):
    """手动添加概念间关系（支持 target_id 或 target_name）"""
    if data is None:
        data = {}
    source_id = data.get("source_id")
    target_id = data.get("target_id")
    target_name = data.get("target_name")

    # 如果传的是概念名称，查找其 ID
    if not target_id and target_name:
        conn = db.get_db()
        try:
            row = conn.execute(
                "SELECT id FROM concepts WHERE name = ?", (target_name,)
            ).fetchone()
            if row:
                target_id = row["id"]
            else:
                return {"success": False, "error": f"概念「{target_name}」不存在"}
        finally:
            conn.close()

    if not source_id or not target_id:
        return {"success": False, "error": "需要 source_id 和 target_id（或 target_name）"}

    result = db.add_manual_relation(
        source_id,
        target_id,
        data.get("relation_type", "related"),
        data.get("weight", 1.0),
    )
    return result


@router.delete("/relations/{relation_id}")
def remove_relation_api(relation_id: int):
    """删除关系"""
    conn = db.get_db()
    try:
        conn.execute("DELETE FROM concept_relations WHERE id=?", (relation_id,))
        conn.commit()
    finally:
        conn.close()
    return {"success": True}


@router.get("/stats")
def graph_stats():
    """图谱统计"""
    graph = db.get_graph_data()
    return {
        "nodes": len(graph["nodes"]),
        "edges": len(graph["edges"]),
        "articles": db.get_article_count(),
        "concepts": db.count_concepts(),
    }


@router.post("/import-pdf")
async def import_pdf(file: UploadFile = File(...)):
    """
    上传PDF文件 → 解析 → 入库 → 提取概念 → 关联图谱
    """
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return {"success": False, "error": "请上传PDF文件"}

    # 1. 保存临时文件
    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 2. 用PyMuPDF解析
        import fitz
        doc = fitz.open(tmp_path)
        content_parts = []
        title = ""

        for page in doc:
            text = page.get_text().strip()
            if text:
                content_parts.append(text)
                # 从第一页前200字符提取标题
                if not title and len(text) > 20:
                    title = text.split("\n")[0].strip()[:80]

        doc.close()
        full_text = "\n".join(content_parts)

        if not full_text.strip():
            return {"success": False, "error": "PDF内容为空，无法解析"}

        # 从文件名提取标题（如果没有）
        if not title:
            stem = Path(file.filename).stem
            title = re.sub(r'^[a-zA-Z]+\d*\s*', '', stem)

        # 3. 生成ID并入SQLite
        content_hash = hashlib.md5(full_text.encode()).hexdigest()[:8]
        article_id = f"pdf_{int(time.time())}_{content_hash}"

        # 分类标签
        tags = ["PDF导入"]
        topic_rules = [
            (r"AI|人工智能|GPT|ChatGPT|大模型|机器学习", "AI与科技"),
            (r"量子|物理|科学|数学", "科学思维"),
            (r"决策|选择|判断|预测|概率|风险", "决策与判断"),
            (r"叙事|故事|意义|解释|框架", "叙事与认知"),
            (r"经济|市场|资本|商业|公司", "经济与商业"),
            (r"学习|教育|练习|成长|认知", "学习与成长"),
            (r"演化|进化|生物|基因|人类", "演化与生物"),
            (r"情绪|心理|幸福|自我|人格", "心理与自我"),
        ]
        check_text = f"{title} {full_text[:500]}"
        for pattern, tag in topic_rules:
            if re.search(pattern, check_text, re.IGNORECASE):
                tags.append(tag)

        conn = db.get_db()
        try:
            db.insert_article(conn, {
                "id": article_id,
                "title": title,
                "content": full_text.strip(),
                "source": f"PDF导入: {file.filename}",
                "tags": tags,
                "char_count": len(full_text.strip()),
            })
            conn.commit()

            # 4. 提取概念并关联
            from app.concept_extractor import match_known_concepts, extract_keywords
            known = match_known_concepts(full_text[:3000])
            keywords = extract_keywords(full_text[:3000], top_k=10)

            concept_names = []
            for cname, category in known:
                cid = db.get_or_create_concept(conn, cname, category)
                conn.execute(
                    "INSERT OR IGNORE INTO article_concepts (article_id, concept_id, relevance) VALUES (?, ?, ?)",
                    (article_id, cid, 1.0),
                )
                concept_names.append(cname)

            for kw, weight in keywords:
                if weight < 0.05 or kw in {c[0] for c in known}:
                    continue
                cid = db.get_or_create_concept(conn, kw, "auto")
                conn.execute(
                    "INSERT OR IGNORE INTO article_concepts (article_id, concept_id, relevance) VALUES (?, ?, ?)",
                    (article_id, cid, round(weight, 2)),
                )
                concept_names.append(kw)

            conn.commit()
        finally:
            conn.close()

        # 5. 尝试同步到RAGFlow
        ragflow_uploaded = False
        try:
            from app.ragflow_client import get_client as get_ragflow
            client = get_ragflow()
            ds_id = client.get_or_create_dataset("万维钢知识库")
            if ds_id:
                ragflow_content = f"# {title}\n\n标签: {', '.join(tags)}\n\n{full_text.strip()}"
                ragflow_uploaded = client.upload_document(ds_id, ragflow_content, f"{article_id}.md")
        except Exception:
            pass

        return {
            "success": True,
            "article_id": article_id,
            "title": title,
            "char_count": len(full_text.strip()),
            "concepts": concept_names[:10],
            "tags": tags,
            "ragflow_synced": ragflow_uploaded,
        }

    except Exception as e:
        return {"success": False, "error": f"解析失败: {str(e)}"}

    finally:
        # 清理临时文件
        try:
            Path(tmp_path).unlink()
        except Exception:
            pass
