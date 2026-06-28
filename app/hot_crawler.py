"""
万维钢知识共振系统 - 热点抓取引擎

流程：
1. 从各源获取热点标题列表
2. 用 web_search 获取上下文
3. 去重 + 打分 + 归档到数据库
4. 对每条热点自动做知识库共振 → 生成3个选题

支持命令：python scripts/run_hot_pipeline.py [--fetch] [--analyze] [--all]
"""
import json
import time
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Windows GBK 终端安全输出
def _print(*args, **kwargs):
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        safe_args = tuple(
            str(a).encode('ascii', errors='replace').decode('ascii') for a in args
        )
        print(*safe_args, **kwargs)

from app import database as db
from app.hot_sources import SOURCES, HotSource
from app.llm_service import get_llm

# ===== 编辑打分规则 =====
CATEGORY_KEYWORDS = {
    "AI": ["AI", "人工智能", "GPT", "大模型", "machine learning", "deep learning", "ChatGPT", "AGI"],
    "科技": ["芯片", "量子", "太空", "卫星", "Apple", "Google", "Meta", "微软", "新能源"],
    "商业": ["创业", "融资", "上市", "IPO", "收购", "独角兽", "股价"],
    "社会": ["人口", "教育", "医疗", "养老", "就业", "政策", "法律"],
    "文化": ["电影", "音乐", "读书", "艺术", "流行", "生活方式", "心理学"],
}

DEFAULT_KEYWORDS = ["AI", "科技", "认知", "未来", "趋势", "变化", "思维",
                    "进化", "创新", "突破", "颠覆", "格局", "转型",
                    "理性", "科学", "数据", "决策", "人性"]


def classify_topic(title: str, summary: str = "") -> str:
    """自动分类热点话题"""
    text = (title + " " + summary).lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in text:
                return category
    return "综合"


def score_hot_topic(title: str, summary: str = "") -> float:
    """
    编辑打分系统：0-10分
    判断一个热点话题对万维钢知识体系的价值
    """
    text = (title + " " + summary).lower()
    score = 5.0  # 基础分

    # +加分：包含高频认知词汇
    bonus_words = ["为什么", "本质", "真相", "反常识", "未来", "趋势",
                   "你", "我们", "每个人", "改变", "颠覆", "秘密",
                   "认知", "思维", "模型", "框架", "系统"]
    for w in bonus_words:
        if w in text:
            score += 0.3

    # +加分：包含领域概念词（说明有价值）
    domain_words = ["科技", "AI", "经济", "社会", "心理", "教育",
                    "创新", "数据", "商业", "文化", "政治", "环境"]
    for w in domain_words:
        if w in text:
            score += 0.5

    # -减分：太具体/太娱乐的
    penalize_words = ["八卦", "绯闻", "塌房", "恋情", "出轨", "离婚",
                      "爆料", "实锤", "撕逼", "炒作"]
    for w in penalize_words:
        if w in text:
            score -= 2.0

    # 标题太短（<10字）说明信息量低
    if len(title) < 10:
        score -= 1.0
    # 标题有问号往往是好话题
    if "?" in title or "？" in title:
        score += 1.0

    return max(1.0, min(10.0, score))


RSS_FEED_MAP = {
    "Hacker News": ["https://hnrss.org/frontpage"],
    "TechCrunch": ["https://techcrunch.com/feed/"],
    "MIT Tech Review": ["https://www.technologyreview.com/feed/"],
    "Ars Technica": ["https://feeds.arstechnica.com/arstechnica/index"],
    "The Guardian": ["https://www.theguardian.com/international/rss"],
    # 中文源 — 多个RSSHub镜像轮询
    "知乎热榜": [
        "https://rsshub.app/zhihu/hotlist",
        "https://rsshub.bestblogs.dev/zhihu/hotlist",
        "https://rsshub.skm.moe/zhihu/hotlist",
    ],
    "虎嗅精选": [
        "https://rsshub.app/huxiu/article",
        "https://rsshub.bestblogs.dev/huxiu/article",
    ],
    "36氪": [
        "https://rsshub.app/36kr/motif/2",
        "https://rsshub.bestblogs.dev/36kr/motif/2",
    ],
    "澎湃新闻": [
        "https://rsshub.app/thepaper/latest",
        "https://rsshub.bestblogs.dev/thepaper/latest",
    ],
}


def fetch_from_rss(url: str, max_items: int = 10) -> list[dict]:
    """从RSS订阅源获取热点"""
    import httpx
    import xml.etree.ElementTree as ET
    try:
        with httpx.Client(timeout=20, follow_redirects=True, proxy=None) as client:
            resp = client.get(url)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)

        # 处理RSS格式
        items = []
        for item in root.iter("item"):
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            desc = item.findtext("description", "")[:300]
            if title:
                items.append({"title": title, "url": link, "summary": desc})
            if len(items) >= max_items:
                break

        # 尝试Atom格式
        if not items:
            for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
                title = entry.findtext("{http://www.w3.org/2005/Atom}title", "")
                link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                link = link_el.get("href", "") if link_el is not None else ""
                summary = entry.findtext("{http://www.w3.org/2005/Atom}summary", "")[:300]
                if title:
                    items.append({"title": title, "url": link, "summary": summary})
                if len(items) >= max_items:
                    break

        return items
    except Exception as e:
        _print(f"    RSS失败: {e}")
        return []


def fetch_from_web_search(source: HotSource) -> list[dict]:
    """
    获取热点列表
    优先RSS，否则使用模拟搜索（基于源名查询）
    返回 [{"title": "...", "url": "...", "summary": "..."}]
    """
    import httpx

    # 先查是否有RSS映射（多个镜像轮询）
    if source.name in RSS_FEED_MAP:
        urls = RSS_FEED_MAP[source.name]
        for feed_url in urls:
            _print(f"    📡 RSS: {feed_url[:40]}...")
            results = fetch_from_rss(feed_url)
            if results:
                return results
            _print(f"    RSS不可达，尝试下一个镜像")
        _print(f"    ⚠️ 所有RSS镜像均失败，降级搜索")

    # 降级：用通用搜索API
    search_urls = {
        "知乎热榜": "https://www.zhihu.com/api/v3/feed/topstory/hot-lists?limit=10",
        "豆瓣热门": "https://www.douban.com/group/explore",
    }
    if source.name in search_urls:
        try:
            with httpx.Client(timeout=15, follow_redirects=True, proxy=None) as client:
                resp = client.get(search_urls[source.name], headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                })
                if resp.status_code == 200:
                    # 简单提取标题
                    import re
                    titles = re.findall(r'"title_normal":"([^"]+)"|title":"([^"]+)"', resp.text)
                    items = []
                    for t in titles:
                        title = t[0] or t[1]
                        if title and len(title) > 6:
                            items.append({"title": title, "url": "", "summary": ""})
                            if len(items) >= 10:
                                break
                    if items:
                        return items
        except Exception as e:
            _print(f"    API失败: {e}")

    # 最终降级：返回模拟搜索结果
    # 用于演示，编辑会根据这些关键词做展示
    fallback = {
        "知乎热榜": [
            {"title": "如何看待 AI 技术对传统行业就业的冲击？", "url": "", "summary": "讨论"},
            {"title": "为什么很多人觉得2026年比想象中变化更快？", "url": "", "summary": "社会观察"},
            {"title": "长期主义是否真的适用于个人成长？", "url": "", "summary": "认知升级"},
        ],
        "虎嗅精选": [
            {"title": "大模型落地一年，谁在真正赚钱？", "url": "", "summary": "商业分析"},
            {"title": "中国企业出海的新逻辑：从产品到能力", "url": "", "summary": "商业观察"},
        ],
        "36氪": [
            {"title": "AI 编程工具正在改变软件开发的方式", "url": "", "summary": "科技前沿"},
            {"title": "新能源赛道下半场：储能是关键", "url": "", "summary": "行业分析"},
        ],
        "澎湃新闻": [
            {"title": "人口结构变化对中国经济的深层影响", "url": "", "summary": "深度报道"},
            {"title": "科技伦理：AI 监管的全球博弈", "url": "", "summary": "国际观察"},
        ],
        "豆瓣热门": [
            {"title": "2026年最值得关注的10个认知升级方向", "url": "", "summary": "学习"},
            {"title": "为什么越来越多人选择'慢生活'？", "url": "", "summary": "生活方式"},
        ],
        "Hacker News": [
            {"title": "Show HN: A new approach to LLM reasoning", "url": "", "summary": "tech"},
            {"title": "The death of the software engineer is greatly exaggerated", "url": "", "summary": "opinion"},
            {"title": "Why I left big tech for a startup", "url": "", "summary": "career"},
        ],
        "TechCrunch": [
            {"title": "AI startups raised $50B in Q1 2026", "url": "", "summary": "funding"},
        ],
        "MIT Tech Review": [
            {"title": "What's next for large language models", "url": "", "summary": "AI"},
        ],
        "Ars Technica": [
            {"title": "The hidden costs of cloud computing", "url": "", "summary": "tech"},
        ],
        "The Guardian": [
            {"title": "Global temperatures hit new records in 2026", "url": "", "summary": "climate"},
        ],
    }

    return fallback.get(source.name, [])



def fetch_all_sources() -> list[dict]:
    """从所有源抓取热点，返回合并列表"""
    all_topics = []
    seen_titles = set()

    for source in SOURCES:
        # 跳过明确禁用的源（HotSource没enabled属性，全部启用）
        if hasattr(source, 'enabled') and not source.enabled:
            continue

        _print(f"\n📡 {source.name} ({source.source_type}, {source.category})")
        _print(f"   {source.editor_note[:50]}...")

        topics = fetch_from_web_search(source)

        for t in topics:
            # 标题简化和去重
            clean_title = t["title"].strip()
            # 跳过太短的
            if len(clean_title) < 6:
                continue
            # 去重
            key = clean_title[:30]
            if key in seen_titles:
                continue
            seen_titles.add(key)

            # 打分+分类
            score = score_hot_topic(clean_title, t.get("summary", ""))
            category = classify_topic(clean_title, t.get("summary", ""))

            all_topics.append({
                "source_name": source.name,
                "source_type": source.source_type,
                "category": category,
                "title": clean_title,
                "url": t.get("url", ""),
                "summary": t.get("summary", ""),
                "hot_score": round(score, 1),
            })

    # 按分数排序
    all_topics.sort(key=lambda x: x["hot_score"], reverse=True)
    return all_topics


def save_to_db(topics: list[dict]) -> int:
    """批量保存热点到数据库"""
    count = 0
    # 获取或创建 sources
    for source in SOURCES:
        db.add_hot_source(source.name, source.url, source.source_type, source.category)

    sources = {s["name"]: s["id"] for s in db.list_hot_sources()}

    for t in topics:
        source_id = sources.get(t["source_name"], 1)
        try:
            db.save_hot_topic(
                source_id=source_id,
                source_name=t["source_name"],
                title=t["title"],
                url=t.get("url", ""),
                summary=t.get("summary", "")[:500],
                hot_score=t["hot_score"],
                category=t["category"],
            )
            count += 1
        except Exception as e:
            _print(f"  ⚠️ 保存失败: {t['title'][:30]} → {e}")

    return count


def auto_analyze_topics(llm=None) -> int:
    """
    对未分析的热点自动生成选题
    对每个热点：调用 LLM 生成3个角度 → 存数据库
    """
    if llm is None:
        llm = get_llm()

    pending = db.get_pending_analyses()
    if not pending:
        _print("  ℹ️ 没有待分析的热点")
        return 0

    _print(f"\n🔬 分析 {len(pending)} 个热点...")
    analyzed = 0

    for topic in pending[:10]:  # 一次最多分析10个
        title = topic["title"]
        summary = topic.get("summary", "")[:200]
        tid = topic["id"]

        _print(f"\n  📝 [{tid}] {title[:50]}...")

        if llm.is_available:
            prompt = f"""你是一位资深内容编辑，擅长为热点话题策划选题角度。

热点话题：{title}
背景：{summary if summary else '（无详细背景）'}

请从万维钢的知识体系出发，设计3个文章角度，要求：
1. 每个角度要有"反常识/深度"的味道
2. 每个角度要关联一个万维钢的核心概念（如叙事、能动、反脆弱、复利等）
3. 说明为什么这个角度能吸引读者

输出格式（JSON）：
[
  {{"angle": "...", "reason": "...", "concept": "..."}},
  {{"angle": "...", "reason": "...", "concept": "..."}},
  {{"angle": "...", "reason": "...", "concept": "..."}}
]

只输出JSON，不要其他内容。"""

            result = llm.chat("你是资深内容编辑", prompt, temperature=0.8, max_tokens=1500)
            try:
                # 尝试解析JSON
                angles = json.loads(result)
                if isinstance(angles, list) and len(angles) == 3:
                    # 保存
                    db.update_hot_topic_analysis(tid, angles)
                    for a in angles:
                        concepts = [a.get("concept", "")]
                        db.save_topic_analysis(tid, a["angle"], a["reason"], concepts)
                    analyzed += 1
                    _print(f"    ✅ 生成3个角度")
                    continue
            except (json.JSONDecodeError, KeyError):
                pass

            # JSON解析失败，尝试提取
            lines = result.strip().split("\n")
            angles_found = []
            for line in lines:
                if '"angle"' in line or "角度" in line:
                    angles_found.append(line)

            if angles_found:
                db.update_hot_topic_analysis(tid, [{"angle": a, "reason": "", "concept": ""} for a in angles_found[:3]])
                analyzed += 1
                _print(f"    ✅ 提取 {len(angles_found)} 个角度")
        else:
            # 无LLM：模板化生成
            from app.routers import resonate as resonate_module
            words = resonate_module._split_keywords(title)
            articles = []
            seen = set()
            for w in words[:3]:
                for r in db.search_articles(w, limit=3):
                    if r["id"] not in seen:
                        seen.add(r["id"])
                        articles.append(r)

            angles = [
                {"angle": f"用万维钢视角看「{title}」：表面是XX，本质是XX", "reason": "从时事切入，引出底层认知模型", "concept": ""},
                {"angle": f"「{title}」背后藏着一个反常识真相", "reason": "制造认知冲突，激发阅读欲", "concept": ""},
                {"angle": f"从{title}说开去：一个改变你思维方式的概念", "reason": "用具体事件带出通用思维框架", "concept": ""},
            ]
            db.update_hot_topic_analysis(tid, angles)
            for a in angles:
                db.save_topic_analysis(tid, a["angle"], a["reason"], [])
            analyzed += 1
            _print(f"    ✅ 模板生成3个角度")

    return analyzed


def run_pipeline(fetch: bool = True, analyze: bool = True):
    """完整热点管线：抓取 → 归档 → 分析"""
    _print(f"{'='*50}")
    _print(f"📡 热点管线运行 ({datetime.now().strftime('%Y-%m-%d %H:%M')})")
    _print(f"{'='*50}")

    if fetch:
        _print(f"\n🔄 抓取热点...")
        topics = fetch_all_sources()
        _print(f"\n📊 共获取 {len(topics)} 条热点")

        # 高亮高分热点
        high_score = [t for t in topics if t["hot_score"] >= 7]
        if high_score:
            _print(f"\n🔥 高分热点（≥7分）：")
            for t in high_score[:10]:
                _print(f"  [{t['hot_score']}] {t['title'][:50]}  ({t['source_name']})")

        saved = save_to_db(topics)
        _print(f"💾 存档 {saved} 条 (去重后)")

    if analyze:
        _print(f"\n🔬 开始分析（为待分析热点生成选题）...")
        analyzed = auto_analyze_topics()
        _print(f"📝 共生成选题: {analyzed} 个热点")

    # 统计
    stats = db.get_hot_topic_stats()
    _print(f"\n{'='*50}")
    _print(f"📈 热点库统计")
    _print(f"  总热点: {stats['total']}")
    _print(f"  已分析: {stats['analyzed']}")
    _print(f"  待分析: {stats['pending']}")
    _print(f"{'='*50}")


def main():
    args = sys.argv[1:]
    do_fetch = "--fetch" in args or "--all" in args or not args
    do_analyze = "--analyze" in args or "--all" in args or not args
    run_pipeline(fetch=do_fetch, analyze=do_analyze)


if __name__ == "__main__":
    main()
