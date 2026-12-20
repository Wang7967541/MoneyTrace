from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from database.db_manager import PROJECT_ROOT

SETTINGS_FILE = PROJECT_ROOT / "data" / "app_settings.json"

ASSET_KEYS: tuple[str, ...] = (
    "wechat_assets",
    "alipay_assets",
    "other_assets",
)

ASSETS_UPDATED_AT_KEY = "assets_updated_at"
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def _settings_path(path: str | Path | None) -> Path:
    return Path(path) if path else SETTINGS_FILE


def load_user_settings(path: str | Path | None = None) -> dict:
    file = _settings_path(path)
    if not file.exists():
        return {}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_user_settings(
    settings: dict, path: str | Path | None = None
) -> None:
    file = _settings_path(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    temp = file.with_suffix(file.suffix + ".tmp")
    temp.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temp, file)


def _to_amount(value) -> float:
    try:
        return max(0.0, round(float(value), 2))
    except (TypeError, ValueError):
        return 0.0


def get_assets(path: str | Path | None = None) -> dict[str, float]:
    """读取微信 / 支付宝 / 其他资产。

    兼容旧版单一 total_assets：三个键都不存在时，把它视为其他资产。
    """
    settings = load_user_settings(path)
    values = {key: _to_amount(settings.get(key, 0)) for key in ASSET_KEYS}

    if not any(key in settings for key in ASSET_KEYS):
        values["other_assets"] = _to_amount(settings.get("total_assets", 0))

    return values


def get_total_assets(path: str | Path | None = None) -> float:
    """总资产 = 微信 + 支付宝 + 其他。"""
    return round(sum(get_assets(path).values()), 2)


def get_assets_updated_at(path: str | Path | None = None) -> str:
    """资产基准时间（精确到秒）；未设置时返回空字符串。"""
    return str(load_user_settings(path).get(ASSETS_UPDATED_AT_KEY) or "")


def set_assets(
    wechat_assets: float,
    alipay_assets: float,
    other_assets: float,
    path: str | Path | None = None,
) -> dict[str, float]:
    values = {
        "wechat_assets": round(float(wechat_assets), 2),
        "alipay_assets": round(float(alipay_assets), 2),
        "other_assets": round(float(other_assets), 2),
    }
    if any(value < 0 for value in values.values()):
        raise ValueError("资产不能为负数")

    settings = load_user_settings(path)
    settings.update(values)
    settings[ASSETS_UPDATED_AT_KEY] = datetime.now().strftime(
        TIMESTAMP_FORMAT
    )
    settings.pop("total_assets", None)
    save_user_settings(settings, path)
    return values


def set_total_assets(
    value: float, path: str | Path | None = None
) -> float:
    """兼容旧调用：把金额写入其他资产。"""
    set_assets(0.0, 0.0, value, path)
    return round(float(value), 2)

AI_HISTORY_KEY = "ai_chat_history"
AI_USAGE_KEY = "ai_usage_total"
AI_HISTORY_LIMIT = 200


def get_ai_history(path: str | Path | None = None) -> list:
    """读取 AI 对话历史（列表，元素为 dict）。"""
    history = load_user_settings(path).get(AI_HISTORY_KEY)
    return list(history) if isinstance(history, list) else []


def save_ai_history(history: list, path: str | Path | None = None) -> None:
    """保存 AI 对话历史（限制最大条数）。"""
    settings = load_user_settings(path)
    settings[AI_HISTORY_KEY] = list(history)[-AI_HISTORY_LIMIT:]
    save_user_settings(settings, path)


def get_ai_usage_total(path: str | Path | None = None) -> int:
    """累计消耗的 token 数。"""
    try:
        return int(load_user_settings(path).get(AI_USAGE_KEY) or 0)
    except (TypeError, ValueError):
        return 0


def add_ai_usage(tokens: int, path: str | Path | None = None) -> int:
    """累加 token 消耗并返回累计值。"""
    settings = load_user_settings(path)
    try:
        current = int(settings.get(AI_USAGE_KEY) or 0)
    except (TypeError, ValueError):
        current = 0
    settings[AI_USAGE_KEY] = current + max(0, int(tokens))
    save_user_settings(settings, path)
    return settings[AI_USAGE_KEY]