from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from core.ai.analyzer import AIAnalysis, analyze_dataframe
from core.ai.llm_adapter import OpenAICompatibleClient, create_client
from core.ai.prompt_builder import build_qa_messages, summarize_for_prompt
from core.ai.retriever import format_related, rank_bills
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
        "timeout": config.timeout,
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

@dataclass(frozen=True)
class AIAnswer:
    answer: str
    model: str
    sent_summary: str
    range_label: str
    generated_at: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


def _month_bounds(year: int, month: int) -> tuple[str, str, str]:
    start = date(year, month, 1)
    nxt = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    end = nxt - timedelta(days=1)
    return start.isoformat(), end.isoformat(), f"{year}年{month:02d}月"


def _parse_time_range(
    question: str, today: date | None = None
) -> tuple[str | None, str | None, str]:
    """从问题中解析时间范围，返回 (start, end, 标签)；无法识别则为全部时间。"""
    today = today or date.today()
    if any(k in question for k in ("上个月", "上月")):
        first = date(today.year, today.month, 1)
        end = first - timedelta(days=1)
        return _month_bounds(end.year, end.month)
    if any(k in question for k in ("这个月", "本月", "当月")):
        return _month_bounds(today.year, today.month)
    if "去年" in question:
        y = today.year - 1
        return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat(), f"{y}年"
    if "今年" in question:
        return (
            date(today.year, 1, 1).isoformat(),
            today.isoformat(),
            f"{today.year}年",
        )
    m = re.search(r"(\d{4})\s*年", question)
    if m:
        y = int(m.group(1))
        return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat(), f"{y}年"
    m = re.search(r"(\d{1,2})\s*月", question)
    if m:
        mo = int(m.group(1))
        if 1 <= mo <= 12:
            return _month_bounds(today.year, mo)
    return None, None, "全部时间"


def ask_bills(
    question: str,
    db_path: str = DEFAULT_DB_PATH,
    client: OpenAICompatibleClient | None = None,
) -> AIAnswer:
    """账单问答（RAG 简化版）：按问题时间范围取数、算好统计事实，再交给模型归纳回答。"""
    question = (question or "").strip()
    if not question:
        raise AIError("问题不能为空")

    config = load_ai_config()
    if not config.configured:
        raise AIError("未配置 AI_API_KEY，请先在项目根目录的 .env 中填写")

    start, end, label = _parse_time_range(question)
    with DBManager(db_path) as db:
        db.init_table()
        bills = db.query_bills(start_date=start, end_date=end)

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if bills is None or bills.empty:
        return AIAnswer(
            answer=f"在「{label}」范围内没有找到账单数据，换个时间范围试试？",
            model=config.model,
            sent_summary="",
            range_label=label,
            generated_at=generated_at,
        )

    facts = summarize_for_prompt(
        bills, include_merchant=config.send_merchant_details
    )
    # 混合检索：在时间范围内做轻量向量召回，补充“相关明细”上下文
    related = rank_bills(bills, question, k=8)
    facts_block = facts
    if related is not None and not related.empty:
        related_text = format_related(
            related, include_merchant=config.send_merchant_details
        )
        if related_text:
            facts_block = (
                f"{facts}\n\n相关账单明细（按相关度检索 Top {len(related)}，"
                f"仅用于回答“哪些 / 哪几笔 / 具体”类问题）：\n{related_text}"
            )

    active_client = client or create_client(config)
    messages = build_qa_messages(question, facts_block, label)
    if hasattr(active_client, "chat_with_usage"):
        answer, usage = active_client.chat_with_usage(
            messages, max_tokens=600, temperature=0.2
        )
    else:
        answer = active_client.chat(messages, max_tokens=600, temperature=0.2)
        usage = {}

    return AIAnswer(
        answer=answer,
        model=config.model,
        sent_summary=facts_block,
        range_label=label,
        generated_at=generated_at,
        prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
        completion_tokens=int(usage.get("completion_tokens", 0) or 0),
        total_tokens=int(usage.get("total_tokens", 0) or 0),
    )