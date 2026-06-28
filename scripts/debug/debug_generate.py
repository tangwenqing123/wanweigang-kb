"""手动调试生成端点"""
import os, sys
sys.path.insert(0, '.')
# 绕开代理
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)

from app import database as db
from app.routers.resonate import _split_keywords
from app.templates import get_template
from app.llm_service import get_llm
from app.platform_adapter import adapt_for_platform

hot = "AI替代人类"
template_id = "counter_insight"

print("1. 获取模板...")
template = get_template(template_id)
print(f"   OK: {template['name']}")

print("2. 搜索相关文章...")
words = _split_keywords(hot)
print(f"   关键词: {words}")
all_articles = []
seen_ids = set()
for w in words:
    for r in db.search_articles(w, limit=3):
        if r["id"] not in seen_ids:
            seen_ids.add(r["id"])
            full = db.get_article(r["id"])
            if full:
                all_articles.append(full)
print(f"   找到文章: {len(all_articles)}")

print("3. 提取概念...")
concept_names = []
if all_articles:
    a_ids = [a["id"] for a in all_articles[:5]]
    conn = db.get_db()
    rows = conn.execute(
        """SELECT DISTINCT c.name FROM concepts c
           JOIN article_concepts ac ON ac.concept_id = c.id
           WHERE ac.article_id IN ({})""".format(
            ",".join(f"'{x}'" for x in a_ids)
        )
    ).fetchall()
    conn.close()
    concept_names = [r["name"] for r in rows][:8]
print(f"   概念: {concept_names[:5]}")

print("4. 调用LLM...")
llm = get_llm()
print(f"   LLM可用: {llm.is_available}")

article_titles_text = ""
if all_articles:
    article_titles_text = "\n".join(
        [f"- {a['title']} ({a.get('source','')})" for a in all_articles[:5]]
    )
else:
    article_titles_text = "（无）"

concepts_text = "、".join(concept_names[:6]) if concept_names else "（无）"

prompt = template["prompt_template"].format(
    hot_topic=hot,
    concepts=concepts_text,
    article_titles=article_titles_text,
)
print(f"   提示词长度: {len(prompt)} 字")

result = llm.chat("你是写作者", prompt, temperature=0.7, max_tokens=4096)
print(f"5. 生成结果长度: {len(result)}")
print(f"   前200字: {result[:200]}")

print("6. 平台适配...")
for p in ["小红书", "公众号"]:
    adapted = adapt_for_platform(result, p, hot)
    print(f"   {p}: {len(adapted)} chars")

print("7. 保存数据库...")
article_id = db.save_article(0, f"⚡ {hot} — {template['name']}", result, concept_names[:6])
print(f"   article_id: {article_id}")

print("\n✅ 全部完成!")
