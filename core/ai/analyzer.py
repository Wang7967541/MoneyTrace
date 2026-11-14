from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from core.ai.llm_adapter import OpenAICompatibleClient, create_client
from core.ai.prompt_builder import build_messages
from utils.config import AIConfig
from utils.exceptions import AIError


@dataclass(frozen=True)
class AIAnalysis:
    content: str
    model: str
    sent_summary: str
    generated_at: str


def analyze_dataframe(
    df: pd.DataFrame,
    config: AIConfig,
    client: OpenAICompatibleClient | None = None,
) -> AIAnalysis:
    if df is None or df.empty:
        raise AIError("没有可分析的账单数据")

    active_client = client or create_client(config)
    sent_summary, messages = build_messages(
        df, include_merchant=config.send_merchant_details
    )
    content = active_client.chat(messages)

    return AIAnalysis(
        content=content,
        model=config.model,
        sent_summary=sent_summary,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )