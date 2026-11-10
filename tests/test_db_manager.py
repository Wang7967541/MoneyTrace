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

    assert {"transaction_id", "amount", "platform", "counterparty_account"} <= columns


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