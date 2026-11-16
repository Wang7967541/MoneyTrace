import pandas as pd

from service.assets_service import (
    calculate_current_assets,
    get_current_assets,
)
from utils.user_settings import save_user_settings

BASE = {
    "wechat_assets": 1000.0,
    "alipay_assets": 500.0,
    "other_assets": 200.0,
}


def _bills():
    return pd.DataFrame([
        {
            "trade_time": "2026-09-01 10:00:00",
            "amount": 100.0,
            "income_expense": "支出",
            "platform": "微信",
        },
        {
            "trade_time": "2026-11-14 20:00:00",
            "amount": 20.0,
            "income_expense": "支出",
            "platform": "微信",
        },
        {
            "trade_time": "2026-11-15 10:00:00",
            "amount": 50.0,
            "income_expense": "支出",
            "platform": "微信",
        },
        {
            "trade_time": "2026-11-16 10:00:00",
            "amount": 30.0,
            "income_expense": "收入",
            "platform": "支付宝",
        },
        {
            "trade_time": "2026-11-16 11:00:00",
            "amount": 10.0,
            "income_expense": "支出",
            "platform": "其他",
        },
    ])


def test_no_updated_at_returns_base():
    assert calculate_current_assets(_bills(), BASE, "") == BASE


def test_empty_bills_returns_base():
    assert calculate_current_assets(pd.DataFrame(), BASE, "2026-11-14 20:00:00") == BASE


def test_only_transactions_after_updated_at_affect_assets():
    result = calculate_current_assets(
        _bills(), BASE, "2026-11-14 20:00:00"
    )

    assert result == {
        "wechat_assets": 950.0,
        "alipay_assets": 530.0,
        "other_assets": 190.0,
    }


def test_same_second_is_excluded():
    result = calculate_current_assets(
        _bills(), BASE, "2026-11-15 10:00:00"
    )

    assert result["wechat_assets"] == 1000.0


def test_get_current_assets_from_database(tmp_path):
    from database.db_manager import DBManager

    db_path = str(tmp_path / "a.db")
    with DBManager(db_path) as db:
        db.init_table()
        db.insert_bills(pd.DataFrame([
            {
                "transaction_id": "T1",
                "trade_time": "2026-11-01 10:00:00",
                "income_expense": "支出",
                "amount": 10.0,
                "platform": "微信",
            },
            {
                "transaction_id": "T2",
                "trade_time": "2026-11-20 10:00:00",
                "income_expense": "支出",
                "amount": 20.0,
                "platform": "微信",
            },
        ]))

    settings_path = tmp_path / "settings.json"
    save_user_settings(
        {
            "wechat_assets": 100.0,
            "alipay_assets": 0.0,
            "other_assets": 0.0,
            "assets_updated_at": "2026-11-10 00:00:00",
        },
        settings_path,
    )

    result = get_current_assets(db_path, str(settings_path))

    assert result["wechat_assets"] == 80.0