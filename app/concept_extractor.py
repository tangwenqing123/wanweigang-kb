"""
万维钢知识共振系统 - 概念提取器
从文章中提取核心概念，构建概念之间的关系网络
两阶段：关键词初筛 → LLM精炼（可配置）
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
import jieba
import jieba.analyse

# ===== 万维钢体系中的已知核心概念 =====
KNOWN_CONCEPTS = {
    # 逻辑思维100讲核心概念
    "叙事": "认知科学",
    "重尾": "统计学",
    "能动": "心理学",
    "约束": "决策科学",
    "可能": "哲学",
    "内核": "心理学",
    "复利": "经济学",
    "自由能原理": "物理学",
    "认知解耦": "认知科学",
    "身份认同": "心理学",
    "场域": "社会学",
    "探索与利用": "决策科学",
    "共鸣": "心理学",
    "贝叶斯": "统计学",
    "凯利公式": "金融数学",
    "非遍历性": "统计学",
    "反脆弱": "系统科学",
    "期权": "金融学",
    "选择偏差": "统计学",
    "回归均值": "统计学",
    "前景理论": "行为经济学",
    "OODA环": "军事战略",
    "认知负荷": "认知科学",
    "ICAP框架": "教育心理学",
    "刻意练习": "学习方法",
    "心智模型": "认知科学",
    "默会知识": "认知科学",
    "经济租": "经济学",
    "阿尔法": "金融学",
    "供给侧心态": "心理学",
    "WOOP": "心理学",
    "社交资本": "社会学",
    "结构洞": "社会学",
    "自我决定理论": "心理学",
    "主动高认知负荷": "认知科学",
    "参考类": "决策科学",
    "超级预测": "决策科学",
    "信息价值": "信息论",
    "状态杠杆": "心理学",
    "赛道选择": "战略学",
    "颗粒度": "认知科学",
    "因果中介": "统计学",
    "概率分布": "统计学",
    "无免费午餐定理": "数学",

    # 常见跨领域概念
    "AI": "科技",
    "人工智能": "科技",
    "GPT": "科技",
    "大模型": "科技",
    "机器学习": "科技",
    "量子力学": "物理学",
    "演化": "生物学",
    "进化": "生物学",
    "自由意志": "哲学",
    "意识": "哲学/神经科学",
    "权力": "政治学",
    "芯片": "科技/地缘",
    "全球化": "经济学",
    "资本主义": "经济学",
    "社会正义": "政治哲学",
    "噪声": "决策科学",
    "第一性原理": "思维方法",
}

RELATION_PATTERNS = [
    (["不同于", "而不是", "vs", "对比"], "对比"),
    (["基于", "源于", "来自", "根源"], "来源"),
    (["补充", "延伸", "扩展"], "延伸"),
    (["矛盾", "冲突", "对立"], "对立"),
    (["应用", "用于", "实践"], "应用"),
    (["例如", "比如", "案例"], "例证"),
]

# 停用词 - 过滤掉无意义的高频词
STOP_WORDS = set("""
一个 什么 我们 没有 这个 就是 不是 因为 可以 自己
可能 比如 但是 如果 这样 那个 所以 他们 已经 这些
那么 那些 一种 很多 需要 必须 如何 之后 之前 还有
时候 所有 只是 还是 非常 其中 已经 而且 或者 虽然
因为 所以 但是 然而 不过 只是 还是 就是 也是 都是
不是 没有 可以 应该 能够 可能 需要 必须 一定 这样
那个 这个 这些 那些 什么 怎么 怎样 如何 一种 就是
而且 或者 虽然 但是 然而 不过 因为 所以 东西 方法
方式 问题 结果 过程 领域 方面 程度 情况 部分 作用
影响 关系 能力 特点 性质 状态 变化 发展 不同 自己
人们 世界 社会 生活 工作 时间 现在 今天 这个 我们
工具 思维 工具 世界 问题 那些 那么 必须 这些 而是
""".split())

# 只保留有意义的概念的最小长度
MIN_CONCEPT_LEN = 2
# 使用tf-idf提取关键词时只取权重高的
KEYWORD_TOP_K = 15
KEYWORD_MIN_WEIGHT = 0.05


def extract_keywords(text: str, top_k: int = 15) -> list[tuple[str, float]]:
    """用 jieba 提取关键词，返回带权重的结果"""
    sample = text[:2500]
    keywords = jieba.analyse.extract_tags(sample, topK=top_k, withWeight=True)
    # 过滤停用词和短词
    return [(kw, w) for kw, w in keywords if kw not in STOP_WORDS and len(kw) >= MIN_CONCEPT_LEN]


def match_known_concepts(text: str) -> list[tuple[str, str]]:
    """匹配已知概念库中的概念，返回 (概念名, 分类)"""
    found = []
    text_lower = text.lower()
    for concept, category in KNOWN_CONCEPTS.items():
        if concept in text:
            found.append((concept, category))
    return found


def extract_concepts_from_articles(articles: list[dict]) -> dict:
    """
    从文章列表中批量提取概念和关系
    返回: {"concepts": {name: {category}}, "relations": [(src, tgt, type, weight)]}
    """
    concept_articles = defaultdict(list)
    concept_categories = {}
    concept_weight = defaultdict(float)  # 累计权重用于筛选

    for article in articles:
        article_id = article["id"]
        text = article.get("title", "") + " " + (article.get("content", "")[:3000])

        # 1. 匹配已知概念（优先）
        known = match_known_concepts(text)
        for concept_name, category in known:
            concept_articles[concept_name].append(article_id)
            if concept_name not in concept_categories:
                concept_categories[concept_name] = category
            concept_weight[concept_name] += 1.0

        # 2. jieba TF-IDF关键词（过滤停用词）
        keywords = extract_keywords(text, top_k=KEYWORD_TOP_K)
        for kw, weight in keywords:
            if weight < KEYWORD_MIN_WEIGHT:
                continue
            # 跳过全是数字的
            if kw.isdigit():
                continue
            # 跳过已知概念（已经算过了）
            if kw in KNOWN_CONCEPTS:
                continue

            concept_articles[kw].append(article_id)
            if kw not in concept_categories:
                concept_categories[kw] = "auto"
            concept_weight[kw] += weight

    # 过滤：只保留出现 >= 2 篇文章的概念，或已知概念
    filtered_concepts = {}
    for cname, articles_list in concept_articles.items():
        unique_count = len(set(articles_list))
        if cname in KNOWN_CONCEPTS:
            # 已知概念至少出现1次
            if unique_count >= 1:
                filtered_concepts[cname] = articles_list
        elif unique_count >= 2 and concept_weight.get(cname, 0) >= 0.3:
            # 其他概念至少2篇文章+足够权重
            filtered_concepts[cname] = articles_list

    print(f"  已知概念匹配: {sum(1 for c in KNOWN_CONCEPTS if c in filtered_concepts)} 个")

    # 构建关系：同现关系
    concept_pairs = defaultdict(float)
    for article in articles:
        aid = article["id"]
        concepts_in_article = set()
        for cname, alist in filtered_concepts.items():
            if aid in alist:
                concepts_in_article.add(cname)

        clist = list(concepts_in_article)
        for i in range(len(clist)):
            for j in range(i + 1, len(clist)):
                pair = tuple(sorted([clist[i], clist[j]]))
                concept_pairs[pair] += 1.0

    # 过滤低频关系
    relations = []
    for (src, tgt), weight in concept_pairs.items():
        if weight >= 2:
            relations.append({"source": src, "target": tgt, "type": "related", "weight": int(weight)})

    return {
        "concepts": {name: {"category": concept_categories.get(name, "auto")}
                     for name in filtered_concepts},
        "relations": relations,
    }
