from __future__ import annotations

import pandas as pd

from core.classifier.categories import (
    DEFAULT_EXPENSE_CATEGORY,
    DEFAULT_INCOME_CATEGORY,
    EXPENSE,
    INCOME,
)

SUMMARY_COLUMNS = ["income", "expense", "net", "count"]


def _summarize_group(group: pd.DataFrame) -> dict[str, float | int]:
    amounts = pd.to_numeric(group["amount"], errors="coerce").fillna(0.0)
    income = round(float(amounts[group["income_expense"] == INCOME].sum()), 2)
    expense = round(float(amounts[group["income_expense"] == EXPENSE].sum()), 2)
    return {
        "income": income,
        "expense": expense,
        "net": round(income - expense, 2),
        "count": int(len(group)),
    }


def category_summary(df: pd.DataFrame) -> pd.DataFrame:
    """按分类汇总，返回列：category / income / expense / net / count。

    category 为空的记录按收支方向分别落入默认分类。
    结果按支出金额降序，便于直接展示支出排行。
    """
    columns = ["category", *SUMMARY_COLUMNS]
    if df is None or df.empty:
        return pd.DataFrame(columns=columns)

    data = df.copy()
    if "category" not in data.columns:
        data["category"] = ""
    data["category"] = data["category"].fillna("").astype(str).str.strip()

    blank = data["category"] == ""
    data.loc[blank & (data["income_expense"] == EXPENSE), "category"] = (
        DEFAULT_EXPENSE_CATEGORY
    )
    data.loc[blank & (data["income_expense"] == INCOME), "category"] = (
        DEFAULT_INCOME_CATEGORY
    )

    rows = []
    for category, group in data.groupby("category", sort=True):
        rows.append({"category": category, **_summarize_group(group)})

    result = pd.DataFrame(rows, columns=columns)
    return result.sort_values(
        ["expense", "income"], ascending=False
    ).reset_index(drop=True)


def expense_by_category(
    df: pd.DataFrame, limit: int | None = None
) -> pd.DataFrame:
    """只保留有支出的分类，按支出金额降序，可限制条数。"""
    result = category_summary(df)
    result = result[result["expense"] > 0].reset_index(drop=True)
    if limit is not None:
        result = result.head(limit).reset_index(drop=True)
    return result