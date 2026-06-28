"""
万维钢知识共振系统 - Slice 1: PDF解析管道
把 PDF 解析成结构化 JSON

用法：
    python scripts/parse_pdfs.py                         # 只解析逻辑思维100讲
    python scripts/parse_pdfs.py --all                    # 解析全部
    python scripts/parse_pdfs.py --source "精英日课第五季"  # 指定源
"""
import json
import re
import sys
from pathlib import Path
import fitz  # PyMuPDF

# ===== 路径配置 =====
KB_DIR = Path(r"C:\Users\25714\Desktop\总结\个人知识整理\365本听书内容整理\万维刚")
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

SOURCES = {
    "逻辑思维100讲": KB_DIR / "逻辑思维100讲",
    "精英日课第四季": KB_DIR / "万维钢·精英日课（整理版）" / "第四季" / "PDF",
    "精英日课第五季": KB_DIR / "万维钢·精英日课（整理版）" / "第五季" / "PDF",
}

# ===== 分类标签规则 =====
TOPIC_RULES = [
    (r"AI|人工智能|GPT|ChatGPT|大模型|机器学习", "AI与科技"),
    (r"量子|量子力学|物理|科学", "科学思维"),
    (r"决策|选择|判断|预测|概率", "决策与判断"),
    (r"叙事|故事|意义|解释", "叙事与认知"),
    (r"经济|市场|资本|商业|公司", "经济与商业"),
    (r"权力|政治|社会|正义|自由", "政治与社会"),
    (r"学习|教育|练习|成长", "学习与成长"),
    (r"演化|进化|生物|基因|人类", "演化与生物"),
    (r"情绪|心理|幸福|自我", "心理与自我"),
    (r"战争|芯片|地缘|国际", "地缘与战略"),
]


def classify_topic(title: str, content: str) -> list[str]:
    """根据标题+内容打标签"""
    text = f"{title} {content[:500]}"
    tags = []
    for pattern, tag in TOPIC_RULES:
        if re.search(pattern, text, re.IGNORECASE):
            tags.append(tag)
    return tags if tags else ["综合"]


def extract_id(filename: str) -> str:
    """从文件名提取文章ID
    处理重复文件如 wwg034...(1).pdf → 保留完整名避免ID冲突"""
    name = filename.replace(".pdf", "")
    # 只有在确实有重复时，才去除 (1) 后缀并合并
    # 但为了区分，如果有重复，保留第一个完整名称
    # 简单方案：用完整文件名（不含扩展名），不截断
    # 因为文件名本身已经包含足够信息区分
    return name


def parse_pdf(filepath: Path) -> dict | None:
    """解析单个PDF为结构化数据"""
    try:
        doc = fitz.open(str(filepath))
        # 合并所有页文本
        content_parts = []
        title = doc.metadata.get("title", "") or filepath.stem

        for page in doc:
            text = page.get_text().strip()
            if text:
                content_parts.append(text)

        full_text = "\n".join(content_parts)
        if not full_text.strip():
            return None

        # 如果元数据没标题，从文件名和内容提取
        if not title or title == filepath.stem:
            # 从文件名提取更有意义的标题
            stem = filepath.stem
            # 去掉编号前缀，如 "wwg001" "jy001"
            title_candidate = re.sub(r'^[a-zA-Z]+\d*\s*', '', stem)
            title_candidate = re.sub(r'^[：:]\s*', '', title_candidate)
            title = title_candidate if title_candidate else stem

        doc.close()

        file_id = extract_id(filepath.name)
        tags = classify_topic(title, full_text)

        return {
            "id": file_id,
            "filename": filepath.name,
            "title": title,
            "content": full_text.strip(),
            "source": filepath.parent.parent.parent.name
            if "精英日课" in str(filepath) else "逻辑思维100讲",
            "tags": tags,
            "char_count": len(full_text.strip()),
        }
    except Exception as e:
        print(f"  ❌ 解析失败: {filepath.name} → {e}")
        return None


def parse_source(source_name: str, source_dir: Path) -> list[dict]:
    """解析一个数据源的全部PDF"""
    if not source_dir.exists():
        print(f"  ⚠️ 目录不存在: {source_dir}")
        return []

    pdf_files = sorted(source_dir.glob("*.pdf"))
    print(f"\n📂 {source_name} ({len(pdf_files)} 个PDF)")

    results = []
    success = 0
    for i, pdf_path in enumerate(pdf_files, 1):
        # 简单进度
        if i % 20 == 0 or i == 1:
            print(f"  [{i}/{len(pdf_files)}]", end="", flush=True)
        parsed = parse_pdf(pdf_path)
        if parsed:
            results.append(parsed)
            success += 1

    print(f"\n  ✅ 成功: {success}/{len(pdf_files)}")
    return results


def main():
    # 解析命令行参数
    args = sys.argv[1:]
    parse_all = "--all" in args
    specific_source = None
    for arg in args:
        if arg.startswith("--source="):
            specific_source = arg.split("=", 1)[1]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_results = {}

    if specific_source:
        if specific_source in SOURCES:
            sources_to_parse = {specific_source: SOURCES[specific_source]}
        else:
            print(f"❌ 未知数据源: {specific_source}")
            print(f"   可选: {list(SOURCES.keys())}")
            sys.exit(1)
    elif parse_all:
        sources_to_parse = SOURCES
    else:
        # 默认只解析 逻辑思维100讲
        sources_to_parse = {"逻辑思维100讲": SOURCES["逻辑思维100讲"]}

    total = 0
    for source_name, source_dir in sources_to_parse.items():
        articles = parse_source(source_name, source_dir)
        all_results[source_name] = articles
        total += len(articles)

    # 写入 JSON
    output_file = OUTPUT_DIR / "parsed_articles.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    # 也写入分源文件
    for source_name, articles in all_results.items():
        safe_name = source_name.replace(" ", "_")
        part_file = OUTPUT_DIR / f"parsed_{safe_name}.json"
        with open(part_file, "w", encoding="utf-8") as f:
            json.dump(articles, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*50}")
    print(f"📊 解析统计")
    for source_name, articles in all_results.items():
        print(f"  {source_name}: {len(articles)} 篇")
    print(f"  📄 总文章数: {total}")
    print(f"  💾 输出: {output_file}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
