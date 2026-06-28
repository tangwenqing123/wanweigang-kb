"""
万维钢知识共振系统 - DeepSeek LLM 服务
从 .env 读取 API Key，调用 DeepSeek 的大模型 API
"""
import os
import json
import httpx
from pathlib import Path

# .env 文件路径（项目根目录）
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def load_env():
    """加载 .env 文件"""
    if ENV_PATH.exists():
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ[key.strip()] = val.strip().strip("\"'\"")


def get_deepseek_key() -> str:
    """获取 DeepSeek API Key，优先从环境变量"""
    load_env()
    return os.environ.get("DEEPSEEK_API_KEY", "")


# DeepSeek API 配置
DEEPSEEK_BASE = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"


class LLMService:
    """LLM 调用服务"""

    def __init__(self):
        self.api_key = get_deepseek_key()
        self.base_url = os.environ.get("DEEPSEEK_BASE_URL", DEEPSEEK_BASE)
        self.model = os.environ.get("DEEPSEEK_MODEL", DEEPSEEK_MODEL)
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @property
    def is_available(self) -> bool:
        """API Key 是否已配置"""
        return bool(self.api_key)

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.7,
             max_tokens: int = 4096) -> str:
        """调用 DeepSeek Chat API"""
        if not self.is_available:
            return "【提示】请先在项目根目录的 .env 文件中配置 DEEPSEEK_API_KEY"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            # 覆写系统代理，不走 SOCKS5
            old_http = os.environ.pop("HTTP_PROXY", None)
            old_https = os.environ.pop("HTTPS_PROXY", None)
            with httpx.Client(timeout=120) as client:
                resp = client.post(
                    f"{self.base_url}/v1/chat/completions",
                    headers=self.headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"【错误】API 调用失败: {e}"
        finally:
            # 恢复代理
            if old_http:
                os.environ["HTTP_PROXY"] = old_http
            if old_https:
                os.environ["HTTPS_PROXY"] = old_https


# 单例
_service = None


def get_llm() -> LLMService:
    global _service
    if _service is None:
        _service = LLMService()
    return _service
