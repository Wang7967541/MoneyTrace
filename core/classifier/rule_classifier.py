from __future__ import annotations

from collections.abc import Mapping

import pandas as pd

from core.classifier.categories import (
    DEFAULT_EXPENSE_CATEGORY,
    DEFAULT_INCOME_CATEGORY,
    EXPENSE_RULES,
    INCOME,
    INCOME_RULES,
    TEXT_FIELDS,
)
from database.db_manager import DBManager, DEFAULT_DB_PATH


def _record_text(record: Mapping) -> str:
    return " ".join(
        str(record.get(field) or "") for field in TEXT_FIELDS
    ).lower()


def classify_record(record: Mapping) -> str:
    """按关键词规则给单条账单分类。

    收入与支出使用各自的规则集；未命中时分别落到「其他收入 / 其他支出」。
    """
    is_income = str(record.get("income_expense") or "") == INCOME
    rules = INCOME_RULES if is_income else EXPENSE_RULES
    default = DEFAULT_INCOME_CATEGORY if is_income else DEFAULT_EXPENSE_CATEGORY

    text = _record_text(record)
    for rule in rules:
        if any(keyword.lower() in text for keyword in rule.keywords):
            return rule.category
    return default


def classify_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """为 DataFrame 增加 category 列（不修改原对象）。"""
    data = df.copy()
    if data.empty:
        data["category"] = pd.Series(dtype="str")
        return data

    data["category"] = [
        classify_record(record) for record in data.to_dict("records")
    ]
    return data


def classify_database(
    db_path: str = DEFAULT_DB_PATH, overwrite: bool = False
) -> dict[str, int]:
    """为库内账单补充分类标签。

    Args:
        db_path: 数据库路径
        overwrite: True 时重算全部分类；否则只处理 category 为空的记录

    Returns:
        {"updated": 更新条数, "skipped": 已分类跳过条数}
    """
    with DBManager(db_path) as db:
        db.init_table()
        bills = db.query_bills()
        if bills.empty:
            return {"updated": 0, "skipped": 0}

        mapping: dict[str, str] = {}
        skipped = 0
        for record in bills.to_dict("records"):
            existing = str(record.get("category") or "").strip()
            if existing and not overwrite:
                skipped += 1
                continue
            mapping[str(record["transaction_id"])] = classify_record(record)

        updated = db.update_categories(mapping) if mapping else 0
    return {"updated": updated, "skipped": skipped}