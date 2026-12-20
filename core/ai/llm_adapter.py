from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from utils.config import AIConfig
from utils.exceptions import AIError


def _as_int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


class OpenAICompatibleClient:
    """OpenAI Chat Completions 兼容客户端。

    仅依赖标准库，方便打包；错误信息不会包含 API Key。
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: int = 60,
        urlopen: Callable[..., Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self._urlopen = urlopen or urllib.request.urlopen

    def chat(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 800,
        temperature: float = 0.3,
    ) -> str:
        text, _ = self.chat_with_usage(messages, max_tokens, temperature)
        return text

    def chat_with_usage(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 800,
        temperature: float = 0.3,
    ) -> tuple[str, dict[str, int]]:
        """发起对话请求，返回 (文本, token 用量)。"""
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with self._urlopen(request, timeout=self.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                pass
            raise AIError(f"模型接口返回 HTTP {exc.code}：{detail}") from exc
        except urllib.error.URLError as exc:
            raise AIError(f"无法连接模型服务：{exc.reason}") from exc
        except (TimeoutError, OSError) as exc:
            raise AIError("模型请求超时或网络异常，请稍后重试") from exc

        try:
            data = json.loads(body)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIError("模型返回格式无法解析") from exc

        text = str(content).strip()
        if not text:
            raise AIError("模型返回了空结果")

        raw = data.get("usage") if isinstance(data, dict) else None
        raw = raw if isinstance(raw, dict) else {}
        usage = {
            "prompt_tokens": _as_int(raw.get("prompt_tokens")),
            "completion_tokens": _as_int(raw.get("completion_tokens")),
            "total_tokens": _as_int(raw.get("total_tokens")),
        }
        return text, usage


def create_client(config: AIConfig) -> OpenAICompatibleClient:
    if not config.configured:
        raise AIError("未配置 AI_API_KEY，请先在项目根目录的 .env 中填写")
    return OpenAICompatibleClient(
        base_url=config.base_url,
        api_key=config.api_key,
        model=config.model,
        timeout=config.timeout,
    )