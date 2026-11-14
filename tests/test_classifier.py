import pandas as pd
import pytest

from core.classifier.categories import (
    DEFAULT_EXPENSE_CATEGORY,
    DEFAULT_INCOME_CATEGORY,
)
from core.classifier.rule_classifier import (
    classify_dataframe,
    classify_database,
    classify_record,
)
from core.classifier.stats_calculator import category_summary, expense_by_category
from database.db_manager import DBManager


def _record(**overrides):
    record = {
        "transaction_id": "T1",
        "trade_time": "2026-09-01 10:00:00",
        "trade_type": "商户消费",
        "counterparty": "",
        "counterparty_account": "",
        "goods_description": "",
        "income_expense": "支出",
        "amount": 10.0,
        "payment_method": "零钱",
        "trade_status": "支付成功",
        "merchant_id": "",
        "remark": "",
        "category": "",
        "platform": "微信",
    }
    record.update(overrides)
    return record


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (_record(counterparty="美团外卖"), "餐饮美食"),
        (_record(counterparty="滴滴出行"), "交通出行"),
        (_record(goods_description="高德地图酒店订单"), "旅游住宿"),
        (_record(counterparty="京东商城"), "购物消费"),
        (_record(counterparty="国家电网"), "生活缴费"),
        (_record(counterparty="协和医院"), "医疗健康"),
        (_record(counterparty="中国移动"), "生活缴费"),
        (_record(counterparty="湖北联通"), "生活缴费"),
        (_record(counterparty="丰巢"), "生活缴费"),
        (_record(counterparty="云裳物联"), "生活缴费"),
        (_record(counterparty="松果出行"), "交通出行"),
        (_record(goods_description="龙门石窟 大学生票"), "旅游住宿"),
        (_record(goods_description="白马寺 半价票"), "旅游住宿"),
        (_record(counterparty="零食牧歌"), "餐饮美食"),
        (_record(counterparty="网易云音乐主站"), "娱乐休闲"),
        (_record(counterparty="窝趣云打印"), "教育学习"),
        (_record(counterparty="未知商户"), DEFAULT_EXPENSE_CATEGORY),
    ],
)
def test_classify_expense_record(record, expected):
    assert classify_record(record) == expected


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (_record(income_expense="收入", trade_type="高德-退款"), "退款"),
        (_record(income_expense="收入", remark="工资"), "工资薪酬"),
        (
            _record(
                income_expense="收入",
                goods_description="转账备注:微信转账",
            ),
            "转账红包",
        ),
        (_record(income_expense="收入", trade_type="余额宝收益"), "理财收益"),
        (_record(income_expense="收入", counterparty="某人"), DEFAULT_INCOME_CATEGORY),
    ],
)
def test_classify_income_record(record, expected):
    assert classify_record(record) == expected


def test_classify_dataframe_returns_new_frame_with_category():
    df = pd.DataFrame([_record(counterparty="美团外卖")])

    result = classify_dataframe(df)

    assert "category" in result.columns
    assert result.iloc[0]["category"] == "餐饮美食"
    assert df.iloc[0]["category"] == ""


def test_classify_dataframe_empty_frame():
    result = classify_dataframe(pd.DataFrame())

    assert result.empty
    assert "category" in result.columns


def test_classify_database_backfills_then_overwrites(tmp_path):
    db_path = str(tmp_path / "a.db")
    with DBManager(db_path) as db:
        db.init_table()
        db.insert_bills(pd.DataFrame([
            _record(transaction_id="T1", counterparty="美团外卖"),
            _record(transaction_id="T2", counterparty="滴滴出行"),
        ]))

    first = classify_database(db_path)
    assert first == {"updated": 2, "skipped": 0}

    with DBManager(db_path) as db:
        categories = set(db.query_bills()["category"])
    assert categories == {"餐饮美食", "交通出行"}

    second = classify_database(db_path)
    assert second == {"updated": 0, "skipped": 2}

    third = classify_database(db_path, overwrite=True)
    assert third == {"updated": 2, "skipped": 0}


def test_classify_database_empty(tmp_path):
    assert classify_database(str(tmp_path / "a.db")) == {
        "updated": 0, "skipped": 0,
    }


def test_category_summary_sorts_by_expense_desc():
    df = pd.DataFrame([
        _record(income_expense="支出", amount=100, category="餐饮美食"),
        _record(income_expense="支出", amount=50, category="餐饮美食"),
        _record(income_expense="支出", amount=200, category="交通出行"),
        _record(income_expense="收入", amount=30, category="退款"),
    ])

    result = category_summary(df)

    assert list(result["category"]) == ["交通出行", "餐饮美食", "退款"]
    food = result[result["category"] == "餐饮美食"].iloc[0]
    assert food["expense"] == 150.0
    assert food["count"] == 2


def test_category_summary_fills_blank_category_by_direction():
    df = pd.DataFrame([
        _record(income_expense="支出", amount=10, category=""),
        _record(income_expense="收入", amount=20, category=""),
    ])

    result = category_summary(df)

    assert set(result["category"]) == {
        DEFAULT_EXPENSE_CATEGORY, DEFAULT_INCOME_CATEGORY,
    }


def test_expense_by_category_filters_income_and_limits():
    df = pd.DataFrame([
        _record(income_expense="支出", amount=100, category="餐饮美食"),
        _record(income_expense="支出", amount=200, category="交通出行"),
        _record(income_expense="收入", amount=30, category="退款"),
    ])

    result = expense_by_category(df, limit=1)

    assert len(result) == 1
    assert result.iloc[0]["category"] == "交通出行"


def test_category_summary_empty_columns():
    assert list(category_summary(pd.DataFrame()).columns) == [
        "category", "income", "expense", "net", "count",
    ]