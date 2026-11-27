from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import flet as ft
import pandas as pd
import pytest

from ui.components.charts import monthly_bar_chart
from ui.components.common import (
    AppState,
    bill_row,
    empty_state,
    format_money,
    format_signed_money,
    metric_card,
)
from ui.pages import (
    add_record,
    ai_analysis,
    bill_list,
    dashboard,
    settings,
    statistics,
    upload,
)


def _bill_row_series():
    return pd.Series({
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
        "platform": "微信",
    })


def test_format_money():
    assert format_money(0) == "¥0.00"
    assert format_money(1234.5) == "¥1,234.50"


def test_format_signed_money():
    assert format_signed_money(10, "收入") == "+¥10.00"
    assert format_signed_money(10, "支出") == "-¥10.00"


def test_bill_row_returns_control():
    control = bill_row(_bill_row_series())
    assert isinstance(control, ft.Control)


def test_metric_card_returns_control():
    control = metric_card(
        "收入", "¥1.00", ft.Icons.TRENDING_UP, ft.Colors.GREEN, "副标题"
    )
    assert isinstance(control, ft.Control)
    assert control.col == {"xs": 6, "md": 3}


def test_empty_state_returns_control():
    assert isinstance(empty_state("暂无数据"), ft.Control)


def test_monthly_bar_chart_empty():
    empty = pd.DataFrame(columns=["month", "income", "expense", "net", "count"])
    assert isinstance(monthly_bar_chart(empty), ft.Control)


def test_monthly_bar_chart_with_data():
    monthly = pd.DataFrame([
        {"month": "2026-09", "income": 500.0, "expense": 1200.0, "net": -700.0, "count": 10},
        {"month": "2026-10", "income": 0.0, "expense": 200.0, "net": -200.0, "count": 3},
    ])
    assert isinstance(monthly_bar_chart(monthly), ft.Control)


@pytest.mark.parametrize(
    "builder",
    [
        dashboard.build,
        bill_list.build,
        statistics.build,
        settings.build,
        ai_analysis.build,
        upload.build,
        add_record.build,
    ],
)
def test_page_build_with_empty_database(tmp_path, builder):
    page = MagicMock()
    state = AppState(db_path=str(tmp_path / "a.db"))

    control = builder(page, state)

    assert isinstance(control, ft.Control)


def test_nav_items_have_unique_labels():
    from ui.app import NAV_ITEMS, PAGE_BUILDERS

    labels = [label for _, label, _ in NAV_ITEMS]
    assert labels == ["首页", "账单", "统计", "我的"]
    assert {"home", "bills", "stats", "mine", "upload", "ai"} <= set(
        PAGE_BUILDERS
    )

def test_main_builds_wide_and_narrow_layout(monkeypatch, tmp_path):
    import ui.app as app

    monkeypatch.setattr(app, "DEFAULT_DB_PATH", str(tmp_path / "a.db"))

    page = MagicMock()
    page.width = 1200
    app.main(page)

    assert isinstance(page.controls[0], ft.Row)

    page.width = 400
    page.on_resize(None)

    assert isinstance(page.controls[0], ft.Column)

def test_materialize_picked_file_prefers_local_path(tmp_path):
    from ui.pages.upload import _materialize_picked_file

    picked = SimpleNamespace(
        path=str(tmp_path / "a.csv"), bytes=None, name="a.csv"
    )

    path, error = _materialize_picked_file(picked)

    assert path == str(tmp_path / "a.csv")
    assert error == ""


def test_materialize_picked_file_writes_bytes_to_temp():
    from ui.pages.upload import _materialize_picked_file

    content = b"header1,header2\nvalue1,value2\n"
    picked = SimpleNamespace(path=None, bytes=content, name="bill.csv")

    path, error = _materialize_picked_file(picked)

    assert error == ""
    assert path.endswith(".csv")
    assert Path(path).read_bytes() == content


def test_materialize_picked_file_without_path_or_bytes():
    from ui.pages.upload import _materialize_picked_file

    picked = SimpleNamespace(path=None, bytes=None, name="bill.csv")

    path, error = _materialize_picked_file(picked)

    assert path == ""
    assert "未返回文件内容" in error