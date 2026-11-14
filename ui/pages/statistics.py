from __future__ import annotations

import flet as ft

from core.classifier.stats_calculator import expense_by_category
from service.stats_service import monthly_summary, platform_summary, summarize
from ui.components import charts
from ui.components.common import (
    ACCENT_COLOR,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    AppState,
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
    platforms = platform_summary(bills)
    categories = expense_by_category(bills, limit=8)

    monthly_rows = (
        [_summary_card("月份", str(row["month"]), row) for _, row in monthly.iterrows()]
        if not monthly.empty
        else [empty_state("暂无月度数据")]
    )
    platform_rows = (
        [_summary_card("平台", str(row["platform"]), row) for _, row in platforms.iterrows()]
        if not platforms.empty
        else [empty_state("暂无平台数据")]
    )
    category_rows = (
        [_summary_card("分类", str(row["category"]), row) for _, row in categories.iterrows()]
        if not categories.empty
        else [empty_state("暂无分类数据")]
    )

    return ft.Column(
        [
            page_title("统计", "按月与平台聚合，净额已计入退款抵消"),
            ft.ResponsiveRow(
                [
                    metric_card("总收入", format_money(summary["income"]),
                                ft.Icons.TRENDING_UP, INCOME_COLOR),
                    metric_card("总支出", format_money(summary["expense"]),
                                ft.Icons.TRENDING_DOWN, EXPENSE_COLOR),
                    metric_card("净额", format_money(summary["net"]),
                                ft.Icons.ACCOUNT_BALANCE_WALLET, ACCENT_COLOR),
                    metric_card("笔数", str(summary["count"]),
                                ft.Icons.RECEIPT_LONG, ft.Colors.BLUE),
                ],
                spacing=12,
                run_spacing=12,
            ),
            section_title("月度趋势"),
            charts.monthly_bar_chart(monthly),
            section_title("按月明细"),
            ft.Column(monthly_rows, spacing=8),
            section_title("支出分类"),
            ft.Column(category_rows, spacing=8),
            section_title("按平台明细"),
            ft.Column(platform_rows, spacing=8),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )


def _summary_card(key_title: str, key_value: str, row) -> ft.Control:
    net_color = INCOME_COLOR if float(row["net"]) >= 0 else EXPENSE_COLOR
    return ft.Container(
        padding=12,
        border_radius=10,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(key_value, size=14, weight=ft.FontWeight.W_600),
                        ft.Text(f'{int(row["count"])} 笔', size=11, color=MUTED_COLOR),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Row(
                    [
                        _metric_item("收入", format_money(row["income"]), INCOME_COLOR),
                        _metric_item("支出", format_money(row["expense"]), EXPENSE_COLOR),
                        _metric_item("净额", format_money(row["net"]), net_color),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ],
            spacing=8,
        ),
    )


def _metric_item(label: str, value: str, color) -> ft.Control:
    return ft.Column(
        [
            ft.Text(label, size=10, color=MUTED_COLOR),
            ft.Text(value, size=13, weight=ft.FontWeight.W_600, color=color),
        ],
        spacing=2,
    )