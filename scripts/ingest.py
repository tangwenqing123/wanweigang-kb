"""
万维钢知识库 - 全量导入管道（带去重 + RAGFlow同步）
用法：
    python scripts/ingest.py                     # 只导入逻辑思维100讲
    python scripts/ingest.py --all               # 导入全部731篇
    python scripts/ingest.py --source "精英日课第四季"
    python scripts/ingest.py --all --ragflow     # 导入全部 + 同步RAGFlow
    python scripts/ingest.py --dry-run           # 试跑，不写库
"""
import json
import sys
import time
import hashlib
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from app import database as db
from app.concept_extractor import extract_concepts_from_articles
from app.ragflow_client import get_client as get_ragflow

# ===== 路径配置 =====
KB_DIR = Path(r"C:\Users\25714\Desktop\总结\个人知识整理\365本听书内容整理\万维刚")
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

SOURCES = {
    "逻辑思维100讲": KB_DIR / "逻辑思维100讲",
    "精英日课第四季": KB_DIR / "万维钢·精英日课（整理版）" / "第四季" / "PDF",
    "精英日课第五季": KB_DIR / "万维钢·精英日课（整理版）" / "第五季" / "PDF",
}


# ===== 去重工具 =====

def content_hash(text: str) -> str:
    """内容MD5哈希，用于检测完全相同的文章"""
    # 只取前5000字做哈希（相似即可判重）
    return hashlib.md5(text[:5000].encode()).hexdigest()


def load_existing_hashes() -> set:
    """加载数据库中已有文章的内容哈希"""
    conn = db.get_db()
    try:
        rows = conn.execute("SELECT content FROM articles").fetchall()
        return {hashlib.md5(r["content"][:5000].encode()).hexdigest() for r in rows if r["content"]}
    finally:
        conn.close()


def load_existing_ids() -> set:
    """加载数据库中已有文章的ID"""
    conn = db.get_db()
    try:
        rows = conn.execute("SELECT id FROM articles").fetchall()
        return {r["id"] for r in rows}
    finally:
        conn.close()


# ===== PDF解析 =====

def parse_pdfs_from_source(source_name: str) -> list[dict]:
    """解析一个数据源的全部PDF（优先用缓存）"""
    safe_name = source_name.replace(" ", "_")
    cache_file = OUTPUT_DIR / f"parsed_{safe_name}.json"

    if cache_file.exists():
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"  [缓存] {cache_file.name} → {len(data)} 篇")
        return data

    print(f"  [解析] {source_name}...")
    import scripts.parse_pdfs as parser
    if source_name in parser.SOURCES:
        articles = parser.parse_source(source_name, parser.SOURCES[source_name])
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(articles, f, ensure_ascii=False, indent=2)
        return articles
    return []


# ===== 多级去重 =====

def deduplicate(articles: list[dict], existing_ids: set, existing_hashes: set,
                verbose: bool = True) -> tuple[list[dict], dict]:
    """
    三级去重：
    1. 文章ID相同 → 跳过
    2. 内容哈希相同 → 跳过（内容完全/高度相似）
    3. 标题完全相同 → 跳过
    返回: (去重后的文章列表, 统计信息)
    """
    stats = {"total": len(articles), "by_id": 0, "by_hash": 0, "by_title": 0, "kept": 0}
    seen_titles = set()
    kept = []

    for a in articles:
        aid = a.get("id", "")
        title = a.get("title", "").strip()
        text = a.get("content", "")
        chash = content_hash(text)

        # Level 1: ID去重
        if aid in existing_ids:
            stats["by_id"] += 1
            continue

        # Level 2: 内容哈希去重
        if chash in existing_hashes:
            stats["by_hash"] += 1
            continue

        # Level 3: 标题去重
        if title and title in seen_titles:
            stats["by_title"] += 1
            continue

        # 通过所有检查
        seen_titles.add(title)
        existing_ids.add(aid)
        existing_hashes.add(chash)
        kept.append(a)
        stats["kept"] += 1

    if verbose and stats["total"] > 0:
        dupes = stats["by_id"] + stats["by_hash"] + stats["by_title"]
        if dupes > 0:
            print(f"  [去重] 总量{stats['total']} → 保留{stats['kept']} "
                  f"(ID:{stats['by_id']} 哈希:{stats['by_hash']} 标题:{stats['by_title']})")
        else:
            print(f"  [去重] 总量{stats['total']} → 保留{stats['kept']} (无重复)")

    return kept, stats


# ===== SQLite导入 =====

def ingest_articles(articles: list[dict], dry_run: bool = False) -> int:
    """批量导入文章到SQLite"""
    if dry_run:
        return len(articles)

    conn = db.get_db()
    count = 0
    try:
        for article in articles:
            if db.insert_article(conn, article):
                count += 1
        conn.commit()
    finally:
        conn.close()
    return count


# ===== 概念提取 =====

def extract_and_store_concepts(articles: list[dict], dry_run: bool = False):
    """提取概念 → 存图谱"""
    if not articles:
        return

    print(f"\n  [概念] 从 {len(articles)} 篇文章提取...")
    result = extract_concepts_from_articles(articles)
    concepts = result["concepts"]
    relations = result["relations"]
    print(f"  [概念] {len(concepts)} 个概念, {len(relations)} 条关系")

    if dry_run:
        return

    conn = db.get_db()
    try:
        # 入库概念
        concept_id_map = {}
        for cname, cinfo in concepts.items():
            cid = db.get_or_create_concept(conn, cname, cinfo.get("category", ""))
            concept_id_map[cname] = cid

        # 关联文章到概念
        for article in articles:
            aid = article["id"]
            text = (article.get("title", "") + " " + article.get("content", "")[:2000]).lower()
            for cname in concepts:
                if cname.lower() in text:
                    cid = concept_id_map[cname]
                    try:
                        conn.execute(
                            "INSERT OR IGNORE INTO article_concepts (article_id, concept_id) VALUES (?, ?)",
                            (aid, cid),
                        )
                    except Exception:
                        pass

        # 入库关系
        for rel in relations:
            db.add_relation(conn, rel["source"], rel["target"],
                           rel.get("type", "related"), rel.get("weight", 1.0))

        conn.commit()
    finally:
        conn.close()

    # 更新article_count
    db.rebuild_article_count()


# ===== RAGFlow同步 =====

def sync_to_ragflow(articles: list[dict], batch_size: int = 30):
    """上传文章到RAGFlow做向量化"""
    if not articles:
        return

    print(f"\n  [RAGFlow] 上传 {len(articles)} 篇...")
    try:
        client = get_ragflow()
        dataset_id = client.get_or_create_dataset("万维钢知识库")
        if not dataset_id:
            print("  [RAGFlow] 无法获取知识库ID，跳过")
            return

        # 获取已存在文档
        existing = set()
        try:
            import httpx
            h = {"Authorization": client.headers.get("Authorization", "")}
            r = httpx.get(
                f"{client.base}/api/v1/datasets/{dataset_id}/documents?page=1&page_size=1000",
                headers=h, timeout=10,
            )
            if r.json().get("code") == 0:
                for doc in r.json().get("data", {}).get("docs", []):
                    if isinstance(doc, dict):
                        existing.add(doc.get("name", ""))
        except Exception:
            pass

        uploaded = 0
        skipped = 0
        for i, article in enumerate(articles):
            fname = f"{article['id']}.md"
            if fname in existing:
                skipped += 1
                continue

            content_parts = [f"# {article['title']}\n"]
            tags = article.get("tags", [])
            if tags:
                content_parts.append(f"标签: {', '.join(tags)}\n")
            content_parts.append(f"\n{article.get('content', '')}")
            full_content = "".join(content_parts)

            try:
                import httpx
                files = {"file": (fname, full_content.encode("utf-8"), "text/markdown")}
                h = {"Authorization": client.headers.get("Authorization", "")}
                r = httpx.post(
                    f"{client.base}/api/v1/datasets/{dataset_id}/documents",
                    headers=h, files=files, timeout=60,
                )
                if r.json().get("code") == 0:
                    uploaded += 1
                else:
                    err = r.json().get("message", "")
                    if "already" not in err.lower():
                        print(f"  [WARN] {fname}: {err[:60]}")
            except Exception as e:
                print(f"  [ERROR] {fname}: {e}")

            if (uploaded + skipped) % batch_size == 0:
                print(f"  [RAGFlow] 进度: {uploaded + skipped}/{len(articles)} (新增{uploaded})")
                time.sleep(0.5)

        print(f"  [RAGFlow] 新增{uploaded} | 跳过{skipped}")

        # 触发解析
        if uploaded > 0:
            print(f"  [RAGFlow] 触发分块解析...")
            time.sleep(2)
            try:
                import httpx
                h = {"Authorization": client.headers.get("Authorization", ""),
                     "Content-Type": "application/json"}
                r = httpx.get(
                    f"{client.base}/api/v1/datasets/{dataset_id}/documents?page=1&page_size=1000",
                    headers=h, timeout=10,
                )
                docs = r.json().get("data", {}).get("docs", [])
                all_ids = [d.get("id") for d in docs if isinstance(d, dict) and d.get("id")]
                # Batch trigger parsing
                for i in range(0, len(all_ids), 20):
                    batch = all_ids[i:i + 20]
                    httpx.post(
                        f"{client.base}/api/v1/datasets/{dataset_id}/chunks",
                        headers=h, json={"document_ids": batch}, timeout=60,
                    )
                    time.sleep(0.3)
                print(f"  [RAGFlow] 已触发 {len(all_ids)} 篇文档的向量化解析")
            except Exception as e:
                print(f"  [RAGFlow] 触发解析失败: {e}")

    except Exception as e:
        print(f"  [RAGFlow] 同步失败: {e}")


# ===== 主流程 =====

def main():
    args = sys.argv[1:]
    parse_all = "--all" in args
    do_ragflow = "--ragflow" in args
    dry_run = "--dry-run" in args
    specific_source = None
    for arg in args:
        if arg.startswith("--source="):
            specific_source = arg.split("=", 1)[1]

    print("=" * 60)
    print("  万维钢知识库 - 全量导入（三级去重）")
    print("=" * 60)

    # 1. 初始化
    db.init_db()
    existing_ids = load_existing_ids()
    existing_hashes = load_existing_hashes()
    print(f"\n[库] 已有 {len(existing_ids)} 篇文章")

    # 2. 确定数据源
    if specific_source:
        if specific_source in SOURCES:
            sources = {specific_source: SOURCES[specific_source]}
        else:
            print(f"[ERROR] 未知数据源: {specific_source}")
            print(f"  可选: {list(SOURCES.keys())}")
            sys.exit(1)
    elif parse_all:
        sources = SOURCES
    else:
        sources = {"逻辑思维100讲": SOURCES["逻辑思维100讲"]}

    # 3. 逐源处理
    all_new_articles = []
    total_stats = {"total": 0, "by_id": 0, "by_hash": 0, "by_title": 0, "kept": 0}

    for sname, sdir in sources.items():
        print(f"\n{'─' * 50}")
        print(f"[源] {sname}")
        if not sdir.exists():
            print(f"  [SKIP] 目录不存在: {sdir}")
            continue

        # 解析
        articles = parse_pdfs_from_source(sname)
        if not articles:
            print(f"  [SKIP] 无文章")
            continue

        # 去重
        kept, stats = deduplicate(articles, existing_ids, existing_hashes)
        for k in total_stats:
            total_stats[k] += stats[k]

        if not kept:
            print(f"  [OK] 全部已存在，跳过")
            continue

        # 入库
        print(f"\n  [SQLite] 导入 {len(kept)} 篇...")
        new_count = ingest_articles(kept, dry_run=dry_run)
        print(f"  [SQLite] 新增 {new_count} 篇")

        # 提取概念
        extract_and_store_concepts(kept, dry_run=dry_run)

        # RAGFlow
        if do_ragflow and not dry_run:
            sync_to_ragflow(kept)

        all_new_articles.extend(kept)

    # 4. 总结
    print(f"\n{'=' * 60}")
    print(f"[完成] 导入完成!")
    print(f"  扫描总量: {total_stats['total']} 篇")
    print(f"  ID重复: {total_stats['by_id']}")
    print(f"  内容哈希重复: {total_stats['by_hash']}")
    print(f"  标题重复: {total_stats['by_title']}")
    print(f"  实际新增: {total_stats['kept']} 篇")

    if not dry_run:
        print(f"  数据库总文章: {db.get_article_count()} 篇")
        print(f"  总概念: {db.count_concepts()} 个")
        graph = db.get_graph_data()
        print(f"  图谱节点: {len(graph['nodes'])} 个")
        print(f"  图谱边: {len(graph['edges'])} 条")

    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
