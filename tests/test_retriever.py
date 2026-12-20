from __future__ import annotations

import pandas as pd

from core.ai.retriever import format_related, rank_bills


def _df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "counterparty": "星巴克",
                "goods_description": "拿铁咖啡",
                "category": "餐饮美食",
                "platform": "微信",
                "income_expense": "支出",
                "amount": 32.0,
                "trade_time": "2026-12-01 08:00:00",
                "remark": "早咖啡",
            },
            {
                "counterparty": "地铁公司",
                "goods_description": "乘车",
                "category": "交通出行",
                "platform": "支付宝",
                "income_expense": "支出",
                "amount": 4.0,
                "trade_time": "2026-12-02 09:00:00",
                "remark": "",
            },
            {
                "counterparty": "公司",
                "goods_description": "工资",
                "category": "工资",
                "platform": "银行",
                "income_expense": "收入",
                "amount": 8000.0,
                "trade_time": "2026-12-05 10:00:00",
                "remark": "",
            },
        ]
    )


def test_rank_by_merchant_keyword():
    result = rank_bills(_df(), "星巴克 咖啡", k=2)
    assert not result.empty
    assert result.iloc[0]["counterparty"] == "星巴克"


def test_rank_by_category():
    result = rank_bills(_df(), "交通出行", k=1)
    assert not result.empty
    assert result.iloc[0]["category"] == "交通出行"


def test_rank_empty_query_returns_empty():
    assert rank_bills(_df(), "   ", k=3).empty


def test_rank_on_empty_frame():
    assert rank_bills(pd.DataFrame(), "餐饮", k=3).empty


def test_format_related_hides_remark_and_number():
    text = format_related(_df().head(1))
    assert "星巴克" in text
    assert "2026-12-01" in text
    # 备注不外泄
    assert "早咖啡" not in text


def test_format_related_can_hide_merchant():
    text = format_related(_df().head(1), include_merchant=False)
    assert "星巴克" not in text
    assert "餐饮美食" in text