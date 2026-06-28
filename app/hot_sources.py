"""
万维钢知识共振系统 - 热点源配置（编辑精选）

根据2026年当下全球内容生态，精选中英文高质量热点源。
编辑策略：
- 国内：知乎（深度讨论）、虎嗅/36氪（商业科技）、澎湃（严肃新闻）
- 国际：HN（科技思辨）、TechCrunch（创业前沿）、MIT Tech（硬核科技）
- 每个源有明确的内容定位和编辑评级
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class HotSource:
    name: str
    url: str
    source_type: str  # "domestic" | "international"
    category: str  # "科技" | "商业" | "社会" | "文化" | "综合"
    method: str  # "rss" | "web_search" | "api"
    editor_note: str  # 为什么选这个源
    priority: int = 0  # 0-10 编辑优先级
    fetch_interval: int = 3600  # 秒


# ===== 编辑精选热点源（2026年6月） =====
SOURCES = [
    # ===== 国内 · 深度讨论 =====
    HotSource(
        name="知乎热榜",
        url="https://www.zhihu.com/hot",
        source_type="domestic",
        category="综合",
        method="web_search",
        priority=10,
        editor_note="中文互联网最有深度的讨论池，话题覆盖科技/社会/文化，且用户素质高，经常产出真知灼见",
    ),
    HotSource(
        name="虎嗅精选",
        url="https://www.huxiu.com/article",
        source_type="domestic",
        category="商业",
        method="web_search",
        priority=8,
        editor_note="商业科技第一手深度分析，比36氪更锐利，更偏向'怎么回事'而非'融资多少'",
    ),
    HotSource(
        name="36氪",
        url="https://36kr.com/information/technology",
        source_type="domestic",
        category="科技",
        method="web_search",
        priority=7,
        editor_note="科技创业风向标，融资/新产品的信息前沿，适合捕捉'下一个风口'",
    ),
    HotSource(
        name="澎湃新闻",
        url="https://www.thepaper.cn",
        source_type="domestic",
        category="社会",
        method="web_search",
        priority=9,
        editor_note="国内严肃新闻标杆，社会议题深度报道，适合做'热点锐评'的素材源",
    ),
    HotSource(
        name="豆瓣热门",
        url="https://www.douban.com",
        source_type="domestic",
        category="文化",
        method="web_search",
        priority=6,
        editor_note="文化/生活方式的热度风向，适合小红书方向的内容选题",
    ),

    # ===== 国际 · 科技前沿 =====
    HotSource(
        name="Hacker News",
        url="https://news.ycombinator.com",
        source_type="international",
        category="科技",
        method="rss",
        priority=10,
        editor_note="全球科技圈最聪明的讨论区，一个话题能上HN首页=全球技术圈在关注",
    ),
    HotSource(
        name="TechCrunch",
        url="https://techcrunch.com",
        source_type="international",
        category="科技",
        method="rss",
        priority=8,
        editor_note="硅谷/全球创业生态的第一信息源，融资/并购/新产品信息密集",
    ),
    HotSource(
        name="MIT Tech Review",
        url="https://www.technologyreview.com",
        source_type="international",
        category="科技",
        method="rss",
        priority=9,
        editor_note="硬核科技趋势的权威来源，AI/生物/气候方向的深度文章质量极高",
    ),
    HotSource(
        name="Ars Technica",
        url="https://arstechnica.com",
        source_type="international",
        category="科技",
        method="rss",
        priority=7,
        editor_note="技术深度分析，擅长把技术用通俗语言讲清楚，适合作为'反常识洞察'的案例来源",
    ),
    HotSource(
        name="The Guardian",
        url="https://www.theguardian.com/international",
        source_type="international",
        category="社会",
        method="rss",
        priority=8,
        editor_note="全球视野的严肃媒体，社会/政治/环境议题覆盖全面，适合跨文化视角",
    ),
]


def get_sources_by_type(stype: str) -> list[HotSource]:
    return [s for s in SOURCES if s.source_type == stype]


def get_sources_by_category(category: str) -> list[HotSource]:
    return [s for s in SOURCES if s.category == category]


def get_editorial_recommendation() -> str:
    """编辑推荐：当前最值得关注的源"""
    return """当前（2026年6月）编辑推荐重点关注：
1. 知乎热榜 — 中文互联网深度讨论第一阵地
2. Hacker News — 全球科技圈最聪明的讨论
3. MIT Tech Review — 硬核科技趋势权威来源

重点关注方向：AI技术落地、全球科技监管、中美国际关系、气候变化、人口结构变化"""
