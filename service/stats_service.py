from __future__ import annotations

import pandas as pd

INCOME = "收入"
EXPENSE = "支出"

SUMMARY_COLUMNS = ["income", "expense", "net", "count"]


def summarize(df: pd.DataFrame) -> dict[str, float | int | str]:
    """汇总收入、支出、净额与笔数。

    口径：金额本身为正数，收支方向由 income_expense 字段区分；
    退款支出与退款收入成对保留，因此净额自然抵消。
    """
    if df is None or df.empty:
        return {
            "count": 0, "income": 0.0, "expense": 0.0, "net": 0.0,
            "start": "", "end": "",
        }

    amounts = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    income = round(float(amounts[df["income_expense"] == INCOME].sum()), 2)
    expense = round(float(amounts[df["income_expense"] == EXPENSE].sum()), 2)

    return {
        "count": int(len(df)),
        "income": income,
        "expense": expense,
        "net": round(income - expense, 2),
        "start": str(df["trade_time"].min()),
        "end": str(df["trade_time"].max()),
    }


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """按月汇总，返回列：month / income / expense / net / count。"""
    columns = ["month", *SUMMARY_COLUMNS]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    data = df.copy()
    data["month"] = data["trade_time"].astype(str).str.slice(0, 7)

    rows = []
    for month, group in data.groupby("month", sort=True):
        summary = summarize(group)
        rows.append({
            "month": month,
            "income": summary["income"],
            "expense": summary["expense"],
            "net": summary["net"],
            "count": summary["count"],
        })
    return pd.DataFrame(rows, columns=columns)


def platform_summary(df: pd.DataFrame) -> pd.DataFrame:
    """按平台汇总，返回列：platform / income / expense / net / count。"""
    columns = ["platform", *SUMMARY_COLUMNS]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    rows = []
    for platform, group in df.groupby("platform", sort=True):
        summary = summarize(group)
        rows.append({
            "platform": platform,
            "income": summary["income"],
            "expense": summary["expense"],
            "net": summary["net"],
            "count": summary["count"],
        })
    return pd.DataFrame(rows, columns=columns)