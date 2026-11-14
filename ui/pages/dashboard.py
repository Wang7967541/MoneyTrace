from __future__ import annotations

import flet as ft

from service.stats_service import monthly_summary, summarize
from ui.components import charts
from ui.components.common import (
    ACCENT_COLOR,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    AppState,
    bill_row,
    empty_state,
    format_money,
    load_bills,
    metric_card,
    page_title,
    section_title,
)


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)
    summary = summarize(bills)
    monthly = monthly_summary(bills)

    recent = bills.sort_values("trade_time", ascending=False).head(6)

    date_range = (
        f'{summary["start"] or "—"} ~ {summary["end"] or "—"}'
        if summary["count"]
        else "暂无数据"
    )

    recent_controls = (
        [bill_row(row) for _, row in recent.iterrows()]
        if not recent.empty
        else [empty_state("还没有账单，去「上传」页导入吧", icon=ft.Icons.UPLOAD_FILE)]
    )

    return ft.Column(
        [
            page_title("概览", f"{date_range} · 数据仅保存在本地"),
            ft.ResponsiveRow(
                [
                    metric_card(
                        "总收入", format_money(summary["income"]),
                        ft.Icons.TRENDING_UP, INCOME_COLOR,
                    ),
                    metric_card(
                        "总支出", format_money(summary["expense"]),
                        ft.Icons.TRENDING_DOWN, EXPENSE_COLOR,
                    ),
                    metric_card(
                        "净额", format_money(summary["net"]),
                        ft.Icons.ACCOUNT_BALANCE_WALLET, ACCENT_COLOR,
                        "收入 - 支出",
                    ),
                    metric_card(
                        "笔数", str(summary["count"]),
                        ft.Icons.RECEIPT_LONG, ft.Colors.BLUE,
                        "已去重",
                    ),
                ],
                spacing=12,
                run_spacing=12,
            ),
            section_title("月度收支"),
            charts.monthly_bar_chart(monthly),
            section_title("最近账单"),
            ft.Column(recent_controls, spacing=8),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )