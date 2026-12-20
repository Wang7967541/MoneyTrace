from __future__ import annotations

import pandas as pd

from core.classifier.categories import EXPENSE, INCOME
from core.classifier.stats_calculator import category_summary

SYSTEM_PROMPT = """你是一名谨慎的个人财务分析助手。
你只会收到聚合后的账单统计，以及最多 15 条按金额排序的商户/商品名称，不会收到交易单号、备注或账号。
请严格基于给定数据回答，不要编造金额、商户或交易。
用简体中文输出：
1. 一段总体结论，不超过 80 字；
2. 3-5 条具体建议，每条单独一行，以 "- " 开头。
不要输出表格，不要重复原始数字清单。"""

USER_PREFIX = "以下是我的账单统计，请分析消费结构并给出可执行建议：\n\n"


def _totals(df: pd.DataFrame) -> tuple[float, float]:
    amounts = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    income = round(float(amounts[df["income_expense"] == INCOME].sum()), 2)
    expense = round(float(amounts[df["income_expense"] == EXPENSE].sum()), 2)
    return income, expense


def _summary_lines(df: pd.DataFrame) -> list[str]:
    income, expense = _totals(df)
    start = str(df["trade_time"].min())[:7]
    end = str(df["trade_time"].max())[:7]
    return [
        "账单统计（金额单位：元）：",
        f"- 时间范围：{start} 至 {end}",
        f"- 笔数：{len(df)}",
        f"- 收入：{income:.2f}",
        f"- 支出：{expense:.2f}",
        f"- 净额：{income - expense:.2f}",
    ]


def _monthly_lines(df: pd.DataFrame) -> list[str]:
    data = df.copy()
    data["month"] = data["trade_time"].astype(str).str.slice(0, 7)
    lines = ["按月："]
    for month, group in data.groupby("month", sort=True):
        income, expense = _totals(group)
        lines.append(
            f"- {month}: 收入 {income:.2f}，支出 {expense:.2f}，"
            f"净额 {income - expense:.2f}，{len(group)} 笔"
        )
    return lines


def _category_lines(df: pd.DataFrame) -> list[str]:
    lines = ["按分类："]
    for _, row in category_summary(df).iterrows():
        expense = float(row["expense"])
        income = float(row["income"])
        if expense == 0 and income == 0:
            continue
        lines.append(
            f"- {row['category']}: 支出 {expense:.2f}，收入 {income:.2f}"
        )
    return lines


def _platform_lines(df: pd.DataFrame) -> list[str]:
    lines = ["按平台："]
    for platform, group in df.groupby("platform", sort=True):
        income, expense = _totals(group)
        lines.append(
            f"- {platform}: 收入 {income:.2f}，支出 {expense:.2f}，{len(group)} 笔"
        )
    return lines


def _merchant_lines(df: pd.DataFrame, limit: int = 15) -> list[str]:
    expenses = df[df["income_expense"] == EXPENSE].copy()
    if expenses.empty:
        return []

    expenses["merchant"] = (
        expenses["counterparty"].fillna("").astype(str).str.strip()
    )
    expenses["goods"] = (
        expenses["goods_description"].fillna("").astype(str).str.strip()
    )
    expenses = expenses[expenses["merchant"] != ""]
    if expenses.empty:
        return []

    expenses["amount"] = pd.to_numeric(
        expenses["amount"], errors="coerce"
    ).fillna(0.0)
    top = (
        expenses.groupby(["merchant", "goods"], as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
        .head(limit)
    )

    lines = [f"支出商户/商品 Top {len(top)}（不含单号与备注）："]
    for _, row in top.iterrows():
        goods = f" / {str(row['goods'])[:40]}" if row["goods"] else ""
        lines.append(
            f"- {str(row['merchant'])[:40]}{goods}：{float(row['amount']):.2f}"
        )
    return lines


def summarize_for_prompt(
    df: pd.DataFrame, include_merchant: bool = True
) -> str:
    """生成发送给模型的文本；绝不包含单号、备注、账号与精确时间。"""
    if df is None or df.empty:
        return "暂无账单数据。"

    lines: list[str] = []
    lines.extend(_summary_lines(df))
    lines.append("")
    lines.extend(_monthly_lines(df))
    lines.append("")
    lines.extend(_category_lines(df))
    lines.append("")
    lines.extend(_platform_lines(df))

    if include_merchant:
        merchant_lines = _merchant_lines(df)
        if merchant_lines:
            lines.append("")
            lines.extend(merchant_lines)

    return "\n".join(lines)


def build_messages(
    df: pd.DataFrame, include_merchant: bool = True
) -> tuple[str, list[dict[str, str]]]:
    text = summarize_for_prompt(df, include_merchant=include_merchant)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PREFIX + text},
    ]
    return text, messages

QA_SYSTEM_PROMPT = """你是个人账单问答助手。
你会收到用户的问题，以及该时间段已计算好的账单统计（金额单位：元）。
规则：
1. 只依据给定统计回答，金额与笔数一律以统计中的数字为准，不要自行计算或编造。
2. 若统计不足以回答问题，直接说明“当前数据无法回答”，不要臆测。
3. 用简体中文，简洁直接，先给结论和关键数字，必要时再分点补充。
4. 不要输出原始数据清单或表格。
5. 若提供了「相关账单明细」，可据此回答“哪些 / 哪几笔 / 具体”类问题；但金额与笔数汇总仍以账单统计为准。"""


def build_qa_messages(
    question: str, fact_text: str, range_label: str
) -> list[dict[str, str]]:
    user = f"问题：{question}\n\n统计时间段：{range_label}\n\n{fact_text}"
    return [
        {"role": "system", "content": QA_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]