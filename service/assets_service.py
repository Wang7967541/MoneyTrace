from __future__ import annotations

import pandas as pd

from database.db_manager import DBManager, DEFAULT_DB_PATH
from utils.user_settings import get_assets, get_assets_updated_at

INCOME = "收入"
EXPENSE = "支出"

PLATFORM_TO_ASSET = {
    "微信": "wechat_assets",
    "支付宝": "alipay_assets",
}


def calculate_current_assets(
    bills: pd.DataFrame,
    base_assets: dict[str, float],
    updated_at: str,
) -> dict[str, float]:
    """基准资产 + 保存时间之后交易的净变动。

    只有交易时间严格晚于 updated_at 的账单才增减资产；
    更早的账单只参与统计，不影响资产。
    """
    values = {key: float(value) for key, value in base_assets.items()}
    if bills is None or bills.empty or not updated_at:
        return {key: round(value, 2) for key, value in values.items()}

    data = bills.copy()
    data["trade_time"] = data["trade_time"].astype(str)
    data = data[data["trade_time"] > str(updated_at)]

    for record in data.to_dict("records"):
        asset_key = PLATFORM_TO_ASSET.get(
            str(record.get("platform") or ""), "other_assets"
        )
        if asset_key not in values:
            continue

        try:
            amount = float(record.get("amount") or 0)
        except (TypeError, ValueError):
            continue

        direction = str(record.get("income_expense") or "")
        if direction == INCOME:
            values[asset_key] += amount
        elif direction == EXPENSE:
            values[asset_key] -= amount

    return {key: round(value, 2) for key, value in values.items()}


def get_current_assets(
    db_path: str = DEFAULT_DB_PATH,
    settings_path: str | None = None,
) -> dict[str, float]:
    """读取基准资产并叠加保存时间之后的交易。"""
    base_assets = get_assets(settings_path)
    updated_at = get_assets_updated_at(settings_path)
    if not updated_at:
        return base_assets

    with DBManager(db_path) as db:
        db.init_table()
        bills = db.query_bills()

    return calculate_current_assets(bills, base_assets, updated_at)