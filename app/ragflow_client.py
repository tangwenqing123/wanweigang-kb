"""
万维钢知识共振系统 - RAGFlow 集成
利用已有的 RAGFlow 服务做向量搜索
"""
import json
from typing import Optional
import httpx

import os
from pathlib import Path

# 确保 .env 已加载
def _load_env():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"").strip("'\"")
                    if key not in os.environ or not os.environ[key]:
                        os.environ[key] = val

_load_env()

# RAGFlow 配置
RAGFLOW_BASE = os.environ.get("RAGFLOW_BASE_URL", "http://localhost:9380")
RAGFLOW_KEY = os.environ.get("RAGFLOW_API_KEY", "")
RAGFLOW_EMAIL = os.environ.get("RAGFLOW_EMAIL", "admin@ragflow.io")

HEADERS = {"Authorization": f"Bearer {RAGFLOW_KEY}", "Content-Type": "application/json"}


class RAGFlowClient:
    """RAGFlow API 客户端"""

    def __init__(self):
        self.base = RAGFLOW_BASE
        self.headers = HEADERS
        self._dataset_id: Optional[str] = None

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{self.base}{path}"
        try:
            r = httpx.request(method, url, headers=self.headers, timeout=30, **kwargs)
            return r.json()
        except Exception as e:
            return {"code": -1, "message": str(e)}

    def list_datasets(self) -> list[dict]:
        """列出所有知识库"""
        resp = self._request("GET", "/api/v1/datasets")
        if resp.get("code") == 0:
            return resp.get("data", [])
        return []

    def create_dataset(self, name: str) -> Optional[str]:
        """创建知识库，返回 dataset_id"""
        resp = self._request("POST", "/api/v1/datasets", json={"name": name})
        if resp.get("code") == 0:
            return resp["data"]["id"]
        # 可能已存在
        for ds in self.list_datasets():
            if ds["name"] == name:
                return ds["id"]
        return None

    def get_or_create_dataset(self, name: str = "万维钢知识库") -> str:
        """获取或创建指定名字的知识库"""
        if self._dataset_id:
            return self._dataset_id
        for ds in self.list_datasets():
            if ds["name"] == name:
                self._dataset_id = ds["id"]
                return ds["id"]
        did = self.create_dataset(name)
        if did:
            self._dataset_id = did
        return did

    def list_documents(self, dataset_id: str) -> list[dict]:
        """列出知识库中的文档"""
        resp = self._request("GET", f"/api/v1/datasets/{dataset_id}/documents")
        if resp.get("code") == 0:
            return resp.get("data", [])
        return []

    def upload_document(self, dataset_id: str, content: str, filename: str) -> bool:
        """上传文档内容到知识库（multipart文件上传方式）"""
        url = f"{self.base}/api/v1/datasets/{dataset_id}/documents"
        try:
            files = {"file": (filename, content.encode("utf-8"), "text/markdown")}
            r = httpx.post(url, headers=self.headers, files=files, timeout=60)
            return r.json().get("code") == 0
        except Exception:
            return False

    def search(self, query: str, dataset_id: str, top_k: int = 5,
              similarity_threshold: float = 0.2,
              vector_similarity_weight: float = 0.5) -> list[dict]:
        """语义搜索知识库（混合搜索：向量 + 关键词）"""
        resp = self._request(
            "POST",
            "/api/v1/retrieval",
            json={
                "question": query,
                "dataset_ids": [dataset_id],
                "top_k": top_k,
                "similarity_threshold": similarity_threshold,
                "vector_similarity_weight": vector_similarity_weight,
            },
        )
        if resp.get("code") == 0:
            chunks = resp.get("data", {}).get("chunks", [])
            results = []
            for c in chunks:
                results.append({
                    "id": c.get("chunk_id", ""),
                    "content": c.get("content", ""),
                    "document": c.get("document_name", ""),
                    "similarity": c.get("similarity", 0),
                })
            return results
        return []


# 单例
_client = None


def get_client() -> RAGFlowClient:
    global _client
    if _client is None:
        _client = RAGFlowClient()
    return _client
