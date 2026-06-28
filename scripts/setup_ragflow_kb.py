"""
万维钢知识库 - RAGFlow 向量化配置和导入
创建知识库 → 配置分块参数 → 从SQLite导入文章
"""
import json, os, sys, time, httpx
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 加载环境变量
ENV_PATH = __import__('pathlib').Path(__file__).resolve().parent.parent / '.env'
if ENV_PATH.exists():
    with open(ENV_PATH, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

RAGFLOW_BASE = os.environ.get('RAGFLOW_BASE_URL', 'http://localhost:9380')
RAGFLOW_KEY = os.environ.get('RAGFLOW_API_KEY', '')
HEADERS = {
    'Authorization': f'Bearer {RAGFLOW_KEY}',
    'Content-Type': 'application/json',
}

KB_NAME = '万维钢知识库'

# ============================================================
# 万维钢内容推荐配置
# ============================================================
CHUNK_CONFIG = {
    'chunk_token_num': 512,    # 每块约400个中文字符，适合段落级搜索
    'delimiter': '\n',         # 按自然段落切分
    'similarity_threshold': 0.2,
    'vector_similarity_weight': 0.5,  # 向量50% + 关键词50% 混合搜索
}

# ============================================================
# Step 1: 创建或获取知识库
# ============================================================
def get_or_create_dataset():
    """获取或创建万维钢知识库"""
    # 先查是否已存在
    r = httpx.get(f'{RAGFLOW_BASE}/api/v1/datasets', headers=HEADERS, timeout=10)
    data = r.json()
    if data.get('code') == 0:
        for ds in data.get('data', []):
            if ds.get('name') == KB_NAME:
                ds_id = ds['id']
                doc_count = ds.get('document_count', 0)
                chunk_count = ds.get('chunk_count', 0)
                print(f'[OK] 知识库已存在: {KB_NAME}')
                print(f'     ID: {ds_id} | 文档: {doc_count} | 块: {chunk_count}')
                return ds_id

    # 不存在则创建
    print(f'[创建] 新建知识库: {KB_NAME}')
    r = httpx.post(
        f'{RAGFLOW_BASE}/api/v1/datasets',
        headers=HEADERS,
        json={
            'name': KB_NAME,
            'description': '万维钢731篇文章 — 热点共振 + 选题生成 + 知识图谱',
            'embedding_model': 'bge-m3:latest@Ollama',
            'chunk_method': 'naive',
            'parser_config': {
                'chunk_token_num': CHUNK_CONFIG['chunk_token_num'],
                'delimiter': CHUNK_CONFIG['delimiter'],
                'auto_keywords': 1,     # 自动提取关键词
                'auto_questions': 1,    # 自动生成问题（增强检索）
            },
        },
        timeout=15,
    )
    result = r.json()
    if result.get('code') == 0:
        ds_id = result['data']['id']
        print(f'[OK] 创建成功: {ds_id}')
        # 相似度和混合搜索权重将在每次检索请求中指定，无需在这里配置
        return ds_id
    else:
        print(f'[ERROR] 创建失败: {result}')
        return None


# ============================================================
# Step 2: 从SQLite读取文章并上传
# ============================================================
def upload_articles(dataset_id: str):
    """从本地SQLite读取文章，上传到RAGFlow知识库"""
    from app import database as db

    # 获取已存在的文档名集合
    r = httpx.get(
        f'{RAGFLOW_BASE}/api/v1/datasets/{dataset_id}/documents',
        headers=HEADERS,
        timeout=10,
    )
    existing_names = set()
    if r.json().get('code') == 0:
        for doc in r.json().get('data', []):
            # RAGFlow返回的文档可能是dict或str
            if isinstance(doc, dict):
                existing_names.add(doc.get('display_name', doc.get('name', '')))
            elif isinstance(doc, str):
                existing_names.add(doc)

    articles = db.get_all_articles()
    print(f'\n[导入] 共 {len(articles)} 篇文章，已有 {len(existing_names)} 篇')

    uploaded = 0
    skipped = 0
    batch_size = 20

    for i, article in enumerate(articles):
        fname = f"{article['id']}.md"
        if fname in existing_names:
            skipped += 1
            continue

        # 构造Markdown格式的内容
        content_parts = [f"# {article['title']}\n"]
        tags = article.get('tags', [])
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except Exception:
                tags = []
        if tags:
            content_parts.append(f"标签: {', '.join(tags)}\n")
        content_parts.append(f"\n{article.get('content', '')}")

        full_content = ''.join(content_parts)

        try:
            # RAGFlow需要multipart/form-data文件上传
            files = {
                'file': (fname, full_content.encode('utf-8'), 'text/markdown'),
            }
            r = httpx.post(
                f'{RAGFLOW_BASE}/api/v1/datasets/{dataset_id}/documents',
                headers={'Authorization': f'Bearer {RAGFLOW_KEY}'},
                files=files,
                timeout=60,
            )
            if r.json().get('code') == 0:
                uploaded += 1
            else:
                err_msg = r.json().get('message', '')
                if 'already' in err_msg.lower() or 'exist' in err_msg.lower():
                    skipped += 1
                else:
                    print(f'  [WARN] {fname}: {err_msg[:80]}')
        except Exception as e:
            print(f'  [ERROR] {fname}: {e}')

        if (uploaded + skipped) % batch_size == 0:
            print(f'  进度: {uploaded + skipped}/{len(articles)} (新增: {uploaded})')

    print(f'\n[完成] 新增: {uploaded} | 跳过: {skipped} | 总计: {len(articles)}')

    # RAGFlow需要一些时间解析文档
    if uploaded > 0:
        print(f'\n[等待] RAGFlow正在解析文档...')
        _wait_for_parsing(dataset_id)


def _wait_for_parsing(dataset_id: str, timeout: int = 300):
    """等待文档解析完成"""
    start = time.time()
    while time.time() - start < timeout:
        r = httpx.get(
            f'{RAGFLOW_BASE}/api/v1/datasets/{dataset_id}/documents',
            headers=HEADERS,
            timeout=10,
        )
        if r.json().get('code') == 0:
            docs = r.json().get('data', [])
            total = len(docs)
            # RAGFlow status: "1"=success, "0"=parsing, others=fail
            done = sum(1 for d in docs if d.get('status') == '1')
            failed = sum(1 for d in docs if d.get('status') not in ('0', '1'))
            print(f'\r  解析进度: {done}/{total} 完成, {failed} 失败  ', end='', flush=True)
            if done + failed >= total:
                print()
                break
        time.sleep(3)
    else:
        print(f'\n  [WARN] 解析超时，稍后可手动检查')

    # 显示最终统计
    r = httpx.get(f'{RAGFLOW_BASE}/api/v1/datasets', headers=HEADERS, timeout=10)
    for ds in r.json().get('data', []):
        if ds.get('id') == dataset_id:
            print(f'  [统计] 文档: {ds.get("document_count")} | 块: {ds.get("chunk_count")} | Token: {ds.get("token_num")}')
            break


# ============================================================
# Main
# ============================================================
if __name__ == '__main__':
    print('=' * 50)
    print(f'  万维钢知识库 -> RAGFlow 向量化')
    print(f'  Chunk: {CHUNK_CONFIG["chunk_token_num"]} tokens (~400字)')
    print(f'  混合搜索权重: 向量{CHUNK_CONFIG["vector_similarity_weight"]*100:.0f}% + 关键词{(1-CHUNK_CONFIG["vector_similarity_weight"])*100:.0f}%')
    print('=' * 50)

    ds_id = get_or_create_dataset()
    if not ds_id:
        print('[FAIL] 无法获取知识库ID，退出')
        sys.exit(1)

    upload_articles(ds_id)
    print(f'\n[DONE] 知识库就绪，可以进行向量搜索')
