import pandas as pd

from service.stats_service import monthly_summary, platform_summary, summarize


def _record(trade_time, amount, income_expense, platform="微信"):
    return {
        "trade_time": trade_time,
        "amount": amount,
        "income_expense": income_expense,
        "platform": platform,
    }


def _df(records):
    return pd.DataFrame(records)


def test_summarize_empty_dataframe():
    assert summarize(pd.DataFrame()) == {
        "count": 0, "income": 0.0, "expense": 0.0, "net": 0.0,
        "start": "", "end": "",
    }
    assert summarize(None)["count"] == 0


def test_summarize_totals():
    df = _df([
        _record("2026-09-01 10:00:00", 1200.0, "支出"),
        _record("2026-09-02 10:00:00", 500.0, "收入"),
    ])

    result = summarize(df)

    assert result["count"] == 2
    assert result["income"] == 500.0
    assert result["expense"] == 1200.0
    assert result["net"] == -700.0
    assert result["start"] == "2026-09-01 10:00:00"
    assert result["end"] == "2026-09-02 10:00:00"


def test_monthly_summary_groups_by_month():
    df = _df([
        _record("2026-09-01 10:00:00", 100.0, "支出"),
        _record("2026-09-15 10:00:00", 50.0, "收入"),
        _record("2026-10-01 10:00:00", 200.0, "支出"),
    ])

    result = monthly_summary(df)

    assert list(result["month"]) == ["2026-09", "2026-10"]
    assert result.loc[0, "income"] == 50.0
    assert result.loc[0, "expense"] == 100.0
    assert result.loc[0, "net"] == -50.0
    assert result.loc[0, "count"] == 2
    assert result.loc[1, "expense"] == 200.0


def test_platform_summary_groups_by_platform():
    df = _df([
        _record("2026-09-01 10:00:00", 100.0, "支出", "微信"),
        _record("2026-09-01 10:00:00", 30.0, "支出", "支付宝"),
        _record("2026-09-02 10:00:00", 80.0, "收入", "支付宝"),
    ])

    result = platform_summary(df)

    assert set(result["platform"]) == {"微信", "支付宝"}
    wechat = result.loc[result["platform"] == "微信"].iloc[0]
    alipay = result.loc[result["platform"] == "支付宝"].iloc[0]
    assert wechat["expense"] == 100.0
    assert wechat["income"] == 0.0
    assert alipay["income"] == 80.0
    assert alipay["expense"] == 30.0
    assert alipay["net"] == 50.0


def test_empty_summaries_return_expected_columns():
    assert list(monthly_summary(pd.DataFrame()).columns) == [
        "month", "income", "expense", "net", "count",
    ]
    assert list(platform_summary(pd.DataFrame()).columns) == [
        "platform", "income", "expense", "net", "count",
    ]