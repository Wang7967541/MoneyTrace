import sqlite3

import pandas as pd

from database.db_manager import DBManager
from utils.exporter import (
    backup_database,
    export_bills_csv,
    export_bills_excel,
)


def _df():
    return pd.DataFrame([{
        "transaction_id": "T1",
        "trade_time": "2026-09-01 10:00:00",
        "trade_type": "商户消费",
        "counterparty": "便利店",
        "counterparty_account": "",
        "goods_description": "矿泉水",
        "income_expense": "支出",
        "amount": 3.5,
        "payment_method": "零钱",
        "trade_status": "支付成功",
        "merchant_id": "M1",
        "remark": "",
        "category": "购物消费",
        "platform": "微信",
    }])


def test_backup_database_creates_consistent_copy(tmp_path):
    db_path = str(tmp_path / "money_tracker.db")
    with DBManager(db_path) as db:
        db.init_table()
        db.insert_bills(_df())

    target = backup_database(db_path, tmp_path / "backups")

    assert target.exists()
    conn = sqlite3.connect(target)
    try:
        assert conn.execute("SELECT count(*) FROM bills").fetchone()[0] == 1
    finally:
        conn.close()


def test_backup_database_missing_source_raises(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError):
        backup_database(str(tmp_path / "missing.db"))


def test_backup_keeps_only_latest_files(tmp_path):
    db_path = str(tmp_path / "money_tracker.db")
    with DBManager(db_path) as db:
        db.init_table()

    backup_database(db_path, tmp_path / "backups", keep=2)
    backup_database(db_path, tmp_path / "backups", keep=2)
    backup_database(db_path, tmp_path / "backups", keep=2)

    backups = list((tmp_path / "backups").glob("money_tracker_*.db"))
    assert len(backups) == 2


def test_export_csv_localizes_headers(tmp_path):
    target = tmp_path / "bills.csv"

    export_bills_csv(_df(), target)

    content = target.read_text(encoding="utf-8-sig")
    assert "交易单号" in content
    assert "分类" in content
    assert "T1" in content


def test_export_excel_round_trip(tmp_path):
    target = tmp_path / "bills.xlsx"

    export_bills_excel(_df(), target)

    result = pd.read_excel(target)
    assert len(result) == 1
    assert "金额" in result.columns
    assert "分类" in result.columns
    assert result.iloc[0]["金额"] == 3.5


def test_export_empty_dataframe_creates_file(tmp_path):
    target = tmp_path / "empty.csv"

    export_bills_csv(pd.DataFrame(), target)

    assert target.exists()