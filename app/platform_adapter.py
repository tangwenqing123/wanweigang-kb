"""
万维钢知识共振系统 - 平台风格适配器
根据国内各内容平台的调性，对同一篇文章做差异化适配

覆盖平台：
- 小红书：短段落 + emoji + 标签
- 公众号：结构化排版 + 引用块 + 加粗
- 百家号：SEO优化 + 正式语气
- 抖音：极简短 + 黄金前3秒 + 引导
- 视频号：偏情感 + 节奏舒缓
- 快手：接地气 + 直白
- B站：可详细 + 有梗 + 弹幕互动
"""
import re

# ===== 各平台风格配置 =====

PLATFORM_CONFIG = {
    "小红书": {
        "name": "小红书",
        "emoji_style": "每段1-2个",
        "tone": "亲切分享感，像朋友推荐",
        "length": "300-800字",
        "features": ["段落短（2-3行/段）", "关键句单独成段", "结尾加标签 #认知升级", "适当加 emoji"],
        "description": "视觉清爽、金句驱动、适合碎片化阅读",
    },
    "公众号": {
        "name": "公众号",
        "emoji_style": "尽量少用",
        "tone": "专业深度，像专栏作者",
        "length": "2000-4000字",
        "features": ["分段明确，可用小标题", "加粗关键概念", "引用块引用原文", "结尾加「在看」"],
        "description": "深度内容主阵地，注重信息密度和逻辑",
    },
    "百家号": {
        "name": "百家号",
        "emoji_style": "不用",
        "tone": "正式权威，偏传统媒体",
        "length": "1500-3000字",
        "features": ["标题含关键词 SEO 优化", "段落清晰，逻辑分明", "避免口语化", "末尾加来源标注"],
        "description": "搜索引擎流量，标题和关键词至关重要",
    },
    "抖音": {
        "name": "抖音",
        "emoji_style": "视频内少用，标题可用",
        "tone": "快节奏、高信息密度",
        "length": "30-90秒脚本",
        "features": ["前3秒必炸", "一句话一个信息", "每15秒一个「反转/高潮」", "结尾引导关注"],
        "description": "完播率为王，内容要极度凝练",
    },
    "视频号": {
        "name": "视频号",
        "emoji_style": "标题可用",
        "tone": "偏情感共鸣，节奏比抖音慢",
        "length": "60-120秒脚本",
        "features": ["开头可以讲故事", "节奏舒缓但有层次", "注重情感传递", "结尾引导点赞转发"],
        "description": "社交传播属性强，标题和封面影响大",
    },
    "快手": {
        "name": "快手",
        "emoji_style": "可适当用",
        "tone": "接地气、直接、实诚",
        "length": "30-90秒脚本",
        "features": ["不讲术语，全白话", "开头直接说重点", "老铁文化：实在、不装", "引导互动"],
        "description": "真实感最重要，知识要包装成「经验分享」",
    },
    "B站": {
        "name": "B站",
        "emoji_style": "弹幕风格，可用括号吐槽",
        "tone": "有深度+有趣，像专业UP主",
        "length": "3-10分钟视频脚本",
        "features": ["可以更详细展开", "加入梗和幽默元素", "开头制造悬念", "中间穿插视觉/图表", "结尾互动引导"],
        "description": "知识区受众容忍度高，信息密度可以大",
    },
}


def adapt_for_platform(content: str, platform: str, title: str = "") -> str:
    """
    根据平台风格对文章内容做适配调整
    返回适配后的内容
    """
    config = PLATFORM_CONFIG.get(platform)
    if not config:
        return content

    if platform in ("抖音", "视频号", "快手", "B站"):
        # 视频平台：内容就是脚本，已经由视频模板处理过
        return content

    # 文字平台：做格式适配
    adapted = content

    if platform == "小红书":
        adapted = _adapt_xiaohongshu(adapted, title)
    elif platform == "公众号":
        adapted = _adapt_wechat(adapted, title)
    elif platform == "百家号":
        adapted = _adapt_baijiahao(adapted, title)

    return adapted


def _adapt_xiaohongshu(content: str, title: str) -> str:
    """适配小红书风格"""
    lines = content.split("\n")
    adapted = []

    # 封面标题（如果有）
    adapted.append(f"✨ {title or '认知升级'}")

    for line in lines:
        stripped = line.strip()

        # 跳过纯分隔线
        if not stripped or re.match(r'^[=\-*_]{3,}$', stripped):
            continue

        # 处理已有标题标记
        if stripped.startswith("### ") or stripped.startswith("## "):
            adapted.append("")
            text = re.sub(r'^#+\s*', '', stripped)
            adapted.append(f"**{text}**")
            adapted.append("")
            continue

        # 普通段落：缩短、加换行
        if len(stripped) > 200:
            # 拆成多个短段
            sentences = re.split(r'[。！？]', stripped)
            for s in sentences:
                s = s.strip()
                if s:
                    adapted.append(s + "。" if not s.endswith("。") else s)
                    adapted.append("")
        else:
            adapted.append(stripped)
            adapted.append("")

    # 去掉多余空行
    result = "\n".join(adapted).strip()
    result = re.sub(r'\n{3,}', '\n\n', result)

    # 加标签
    tags = " #认知升级 #思维模型 #深度思考 #万维钢 #个人成长"
    result += "\n\n---\n" + tags

    return result


def _adapt_wechat(content: str, title: str) -> str:
    """适配公众号风格"""
    lines = content.split("\n")
    adapted = []

    for line in lines:
        stripped = line.strip()

        if not stripped:
            adapted.append("")
            continue

        if re.match(r'^#{1,3}\s', stripped):
            # 标题 → 加粗加大
            text = re.sub(r'^#+\s*', '', stripped)
            adapted.append(f"**{text}**")
            adapted.append("")
        elif stripped.startswith("> "):
            # 引用 → 保留
            adapted.append(stripped)
            adapted.append("")
        elif stripped.startswith("- **") or stripped.startswith("* **"):
            # 有加粗的列表项 → 保留
            adapted.append(stripped)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            text = re.sub(r'^[-*]\s*', '', stripped)
            # 检查是否有概念名
            adapted.append(f"- **{text}**" if "：" in text else stripped)
        else:
            adapted.append(stripped)
            adapted.append("")

    result = "\n".join(adapted).strip()
    result = re.sub(r'\n{3,}', '\n\n', result)

    return result


def _adapt_baijiahao(content: str, title: str) -> str:
    """适配百家号风格"""
    lines = content.split("\n")
    adapted = []

    for line in lines:
        stripped = line.strip()

        if not stripped:
            adapted.append("")
            continue

        if re.match(r'^#{1,3}\s', stripped):
            text = re.sub(r'^#+\s*', '', stripped)
            adapted.append(text)
            adapted.append("")
        elif stripped.startswith("> "):
            text = re.sub(r'^>\s*', '', stripped)
            adapted.append(f"「{text}」")
        else:
            adapted.append(stripped)
            adapted.append("")

    result = "\n".join(adapted).strip()

    # 统一加来源声明
    result += "\n\n---\n*（本文内容基于万维钢知识体系分析，仅供参考）*"

    return result


def get_platforms() -> list[dict]:
    """获取所有平台列表"""
    return [
        {"id": "xiaohongshu", "name": "小红书", "type": "图文"},
        {"id": "wechat", "name": "公众号", "type": "图文"},
        {"id": "baijiahao", "name": "百家号", "type": "图文"},
        {"id": "douyin", "name": "抖音", "type": "短视频"},
        {"id": "shipinhao", "name": "视频号", "type": "短视频"},
        {"id": "kuaishou", "name": "快手", "type": "短视频"},
        {"id": "bilibili", "name": "B站", "type": "中视频"},
    ]
