from __future__ import annotations

from core.ai.analyzer import AIAnalysis, analyze_dataframe
from core.ai.llm_adapter import OpenAICompatibleClient
from database.db_manager import DBManager, DEFAULT_DB_PATH
from utils.config import load_ai_config
from utils.exceptions import AIError


def get_ai_status() -> dict[str, object]:
    """返回 AI 配置状态，供界面展示（不返回 API Key）。"""
    config = load_ai_config()
    return {
        "configured": config.configured,
        "base_url": config.base_url,
        "model": config.model,
        "send_merchant_details": config.send_merchant_details,
    }


def analyze_bills(
    db_path: str = DEFAULT_DB_PATH,
    start_date: str | None = None,
    end_date: str | None = None,
    platform: str | None = None,
    client: OpenAICompatibleClient | None = None,
) -> AIAnalysis:
    """读取账单、生成脱敏摘要并调用模型分析。

    Raises:
        AIError: 未配置 Key、无数据或模型请求失败
    """
    config = load_ai_config()
    if not config.configured:
        raise AIError("未配置 AI_API_KEY，请先在项目根目录的 .env 中填写")

    with DBManager(db_path) as db:
        db.init_table()
        bills = db.query_bills(
            start_date=start_date,
            end_date=end_date,
            platform=platform,
        )

    return analyze_dataframe(bills, config, client=client)