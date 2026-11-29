from ui.pages.add_record import (
    _filter_amount_input,
    _parse_time,
    build_manual_record,
    get_latest_draft,
)


def test_parse_time_accepts_full_and_minute_format():
    assert _parse_time("2026-11-27 10:30:15") == "2026-11-27 10:30:15"
    assert _parse_time("2026-11-27 10:30") == "2026-11-27 10:30:00"


def test_parse_time_rejects_invalid_text():
    assert _parse_time("not-a-time") is None
    assert _parse_time("") is None


def test_build_manual_record_auto_classifies_from_remark():
    record = build_manual_record(
        12.5, "支出", "", "午餐 美团", "2026-11-27 12:00:00"
    )

    assert record["amount"] == 12.5
    assert record["platform"] == "手动"
    assert record["income_expense"] == "支出"
    assert record["trade_status"] == "已记账"
    assert record["category"] == "餐饮美食"


def test_build_manual_record_uses_selected_category():
    record = build_manual_record(
        10,
        "收入",
        "",
        "红包",
        "2026-11-27 12:00:00",
        category="转账红包",
    )

    assert record["category"] == "转账红包"

def test_filter_amount_input_keeps_digits_and_one_dot():
    assert _filter_amount_input("12a.3b") == "12.3"
    assert _filter_amount_input("1.2.3") == "1.23"
    assert _filter_amount_input("-5") == "5"
    assert _filter_amount_input(".5") == ".5"
    assert _filter_amount_input("abc") == ""

def test_get_latest_draft_returns_newest_draft(tmp_path):
    import pandas as pd

    from database.db_manager import DBManager

    db_path = str(tmp_path / "a.db")
    with DBManager(db_path) as db:
        db.init_table()
        db.insert_drafts(pd.DataFrame([
            {
                "transaction_id": "D1",
                "trade_time": "2026-11-27 10:00:00",
                "income_expense": "支出",
                "amount": 10.0,
                "platform": "其他",
                "category": "餐饮美食",
            },
            {
                "transaction_id": "D2",
                "trade_time": "2026-11-27 12:00:00",
                "income_expense": "收入",
                "amount": 20.0,
                "platform": "微信",
                "category": "转账红包",
            },
        ]))
        assert db.query_bills().empty

    record = get_latest_draft(db_path)

    assert record["transaction_id"] == "D2"


def test_get_latest_draft_empty(tmp_path):
    assert get_latest_draft(str(tmp_path / "a.db")) is None

def test_build_manual_record_uses_selected_platform():
    record = build_manual_record(
        10,
        "支出",
        "",
        "午餐",
        "2026-11-27 12:00:00",
        category="餐饮美食",
        platform="微信",
    )

    assert record["platform"] == "微信"