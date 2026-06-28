"""将SQLite中的文章同步到RAGFlow"""
import sys, os, httpx, time, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Load .env
env_path = Path(__file__).resolve().parent.parent / ".env"
if env_path.exists():
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

from app import database as db

KEY = os.environ.get("RAGFLOW_API_KEY", "")
BASE = os.environ.get("RAGFLOW_BASE_URL", "http://localhost:9380")
H = {"Authorization": f"Bearer {KEY}"}
DS_ID = "793f8752609711f1a3d6772d371e3d7f"

# Get existing RAGFlow docs
r = httpx.get(f"{BASE}/api/v1/datasets/{DS_ID}/documents?page=1&page_size=2000", headers=H, timeout=30)
existing = set()
if r.json().get("code") == 0:
    for doc in r.json().get("data", {}).get("docs", []):
        if isinstance(doc, dict):
            existing.add(doc.get("name", ""))

print(f"RAGFlow: {len(existing)} docs")

# Get articles from SQLite
articles = db.get_all_articles()
new_articles = [a for a in articles if f"{a['id']}.md" not in existing]
print(f"SQLite: {len(articles)} total, {len(new_articles)} to upload")

if not new_articles:
    print("All synced!")
    sys.exit(0)

# Upload
uploaded = 0
batch_report = 50
for i, a in enumerate(new_articles):
    fname = f"{a['id']}.md"
    tags = a.get("tags", [])
    if isinstance(tags, str):
        try:
            tags = json.loads(tags)
        except Exception:
            tags = []
    content = f"# {a['title']}\n\n标签: {', '.join(tags) if tags else ''}\n\n{a.get('content', '')}"

    try:
        files = {"file": (fname, content.encode("utf-8"), "text/markdown")}
        r2 = httpx.post(
            f"{BASE}/api/v1/datasets/{DS_ID}/documents",
            headers=H, files=files, timeout=90,
        )
        if r2.json().get("code") == 0:
            uploaded += 1
    except Exception as e:
        pass  # skip individual errors in bulk

    if (i + 1) % batch_report == 0:
        print(f"  {i+1}/{len(new_articles)} (new: {uploaded})")

print(f"Upload done: {uploaded}/{len(new_articles)}")

# Trigger parsing
if uploaded > 0:
    print("Triggering chunk parsing...")
    time.sleep(3)
    r = httpx.get(f"{BASE}/api/v1/datasets/{DS_ID}/documents?page=1&page_size=2000", headers=H, timeout=30)
    docs = r.json().get("data", {}).get("docs", [])
    all_ids = [d.get("id") for d in docs if isinstance(d, dict) and d.get("id")]
    print(f"  Triggering {len(all_ids)} docs...")
    for i in range(0, len(all_ids), 20):
        batch = all_ids[i:i + 20]
        httpx.post(
            f"{BASE}/api/v1/datasets/{DS_ID}/chunks",
            headers={**H, "Content-Type": "application/json"},
            json={"document_ids": batch}, timeout=60,
        )
        if i % 100 == 0:
            print(f"  ... {i}/{len(all_ids)}")
    print(f"  Done! {len(all_ids)} docs queued for embedding")
