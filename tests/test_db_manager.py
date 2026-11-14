import sqlite3

import pandas as pd
import pytest

from database.db_manager import DBManager

VALID_RECORD = {
    "transaction_id": "T1",
    "trade_time": "2024-01-01 00:00:00",
    "trade_type": "消费",
    "counterparty": "某店",
    "counterparty_account": "",
    "goods_description": "商品",
    "income_expense": "支出",
    "amount": 3.0,
    "payment_method": "零钱",
    "trade_status": "支付成功",
    "merchant_id": "M1",
    "remark": "",
    "platform": "微信",
}


def _valid_df(**overrides):
    record = dict(VALID_RECORD)
    record.update(overrides)
    return pd.DataFrame([record])


def test_init_table_creates_full_schema(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        columns = {row[1] for row in db.connect().execute("PRAGMA table_info(bills)")}

    assert {
        "transaction_id", "amount", "platform",
        "counterparty_account", "category",
    } <= columns


def test_insert_and_deduplicate(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        first = db.insert_bills(_valid_df())
        second = db.insert_bills(_valid_df())

    assert first == {"inserted": 1, "duplicated": 0, "skipped": 0}
    assert second == {"inserted": 0, "duplicated": 1, "skipped": 0}


def test_amount_is_stored_as_number(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        db.insert_bills(_valid_df(amount="12.50"))
        row = db.connect().execute(
            "SELECT amount, typeof(amount) FROM bills"
        ).fetchone()

    assert row[0] == 12.5
    assert row[1] == "real"


def test_missing_amount_is_skipped(tmp_path):
    df = _valid_df().drop(columns=["amount"])

    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        stats = db.insert_bills(df)
        count = db.connect().execute("SELECT count(*) FROM bills").fetchone()[0]

    assert stats == {"inserted": 0, "duplicated": 0, "skipped": 1}
    assert count == 0


@pytest.mark.parametrize(
    "column", ["transaction_id", "trade_time", "income_expense", "platform"]
)
def test_blank_required_field_is_skipped(tmp_path, column):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        stats = db.insert_bills(_valid_df(**{column: ""}))

    assert stats == {"inserted": 0, "duplicated": 0, "skipped": 1}


def test_nan_amount_is_skipped(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        stats = db.insert_bills(_valid_df(amount=float("nan")))

    assert stats == {"inserted": 0, "duplicated": 0, "skipped": 1}


def test_empty_and_none_dataframe(tmp_path):
    empty_stats = {"inserted": 0, "duplicated": 0, "skipped": 0}

    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        assert db.insert_bills(pd.DataFrame()) == empty_stats
        assert db.insert_bills(None) == empty_stats


def test_migrate_old_schema_adds_column(tmp_path):
    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT UNIQUE NOT NULL,
            trade_time DATETIME NOT NULL,
            trade_type TEXT,
            counterparty TEXT,
            goods_description TEXT,
            income_expense TEXT NOT NULL,
            amount REAL NOT NULL,
            payment_method TEXT,
            trade_status TEXT,
            merchant_id TEXT,
            remark TEXT,
            platform TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()

    with DBManager(str(db_path)) as db:
        db.init_table()
        columns = {row[1] for row in db.connect().execute("PRAGMA table_info(bills)")}
        stats = db.insert_bills(_valid_df())

    assert "counterparty_account" in columns
    assert stats["inserted"] == 1

def test_query_bills_filters(tmp_path):
    records = pd.DataFrame([
        {
            "transaction_id": "T1",
            "trade_time": "2026-09-01 10:00:00",
            "income_expense": "支出",
            "amount": 10.0,
            "platform": "微信",
            "counterparty": "便利店",
            "goods_description": "矿泉水",
            "remark": "",
        },
        {
            "transaction_id": "T2",
            "trade_time": "2026-10-01 10:00:00",
            "income_expense": "收入",
            "amount": 20.0,
            "platform": "支付宝",
            "counterparty": "张三",
            "goods_description": "转账",
            "remark": "",
        },
    ])

    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        db.insert_bills(records)
        all_rows = db.query_bills()
        wechat_rows = db.query_bills(platform="微信")
        october_rows = db.query_bills(
            start_date="2026-10-01", end_date="2026-10-31"
        )
        income_rows = db.query_bills(income_expense="收入")
        keyword_rows = db.query_bills(keyword="张三")

    assert len(all_rows) == 2
    assert list(wechat_rows["transaction_id"]) == ["T1"]
    assert list(october_rows["transaction_id"]) == ["T2"]
    assert list(income_rows["transaction_id"]) == ["T2"]
    assert list(keyword_rows["transaction_id"]) == ["T2"]


def test_query_bills_empty_database_keeps_columns(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        result = db.query_bills()

    assert result.empty
    assert list(result.columns) == DBManager.COLUMNS

def test_default_db_path_is_absolute_project_path():
    from pathlib import Path

    from database.db_manager import DEFAULT_DB_PATH

    path = Path(DEFAULT_DB_PATH)
    assert path.is_absolute()
    assert path.parent.name == "data"
    assert path.name == "money_tracker.db"

def test_update_categories(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()
        db.insert_bills(_valid_df())
        updated = db.update_categories({"T1": "餐饮美食"})
        row = db.query_bills().iloc[0]

    assert updated == 1
    assert row["category"] == "餐饮美食"


def test_update_categories_empty_mapping(tmp_path):
    with DBManager(str(tmp_path / "a.db")) as db:
        db.init_table()

        assert db.update_categories({}) == 0