from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 60


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            values[key] = value
    return values


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: str | None, default: int) -> int:
    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


@dataclass(frozen=True)
class AIConfig:
    base_url: str
    api_key: str
    model: str
    timeout: int
    send_merchant_details: bool

    @property
    def configured(self) -> bool:
        return bool(self.api_key)


def load_ai_config(env_path: str | Path | None = None) -> AIConfig:
    """从环境变量与 .env 读取 AI 配置。

    环境变量优先于 .env；未配置 Key 时 configured 为 False，不会发起请求。
    """
    file_values = _read_env_file(Path(env_path) if env_path else ENV_FILE)

    def get(key: str, default: str = "") -> str:
        return os.environ.get(key) or file_values.get(key) or default

    return AIConfig(
        base_url=get("AI_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
        api_key=get("AI_API_KEY"),
        model=get("AI_MODEL", DEFAULT_MODEL),
        timeout=_as_int(
            os.environ.get("AI_TIMEOUT") or file_values.get("AI_TIMEOUT"),
            DEFAULT_TIMEOUT,
        ),
        send_merchant_details=_as_bool(
            os.environ.get("AI_SEND_MERCHANT_DETAILS")
            or file_values.get("AI_SEND_MERCHANT_DETAILS"),
            True,
        ),
    )

def save_ai_config(
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout: int | None = None,
    send_merchant_details: bool | None = None,
    env_path: str | Path | None = None,
) -> None:
    """把 AI 配置写入 .env（只更新传入的键，其余行保留；api_key 为空则不覆盖）。"""
    path = Path(env_path) if env_path else ENV_FILE

    updates: dict[str, str] = {}
    if base_url is not None and base_url.strip():
        updates["AI_BASE_URL"] = base_url.strip().rstrip("/")
    if api_key is not None and api_key.strip():
        updates["AI_API_KEY"] = api_key.strip()
    if model is not None and model.strip():
        updates["AI_MODEL"] = model.strip()
    if timeout is not None:
        updates["AI_TIMEOUT"] = str(int(timeout))
    if send_merchant_details is not None:
        updates["AI_SEND_MERCHANT_DETAILS"] = (
            "true" if send_merchant_details else "false"
        )
    if not updates:
        return

    existing = (
        path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    )
    written: set[str] = set()
    out: list[str] = []
    for line in existing:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                out.append(f"{key}={updates[key]}")
                written.add(key)
                continue
        out.append(line)
    for key, value in updates.items():
        if key not in written:
            out.append(f"{key}={value}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out).strip() + "\n", encoding="utf-8")