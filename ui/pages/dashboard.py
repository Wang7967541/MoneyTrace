from __future__ import annotations

from datetime import datetime

import flet as ft
import pandas as pd

from service.assets_service import calculate_current_assets

from ui.components.common import (
    BLUE,
    BLUE_WEAK,
    EXPENSE_COLOR,
    GOLD,
    GOLD_WEAK,
    INCOME_COLOR,
    MUTED_COLOR,
    NUM_FONT,
    PRIMARY,
    PURPLE,
    PURPLE_WEAK,
    RADIUS_CARD,
    SHADOW_SOFT,
    SURFACE,
    TEAL,
    TEAL_WEAK,
    TEXT_PRIMARY,
    AppState,
    app_header,
    finance_summary_card,
    format_money,
    load_bills,
    quick_action_card,
)
from utils.user_settings import (
    get_assets,
    get_assets_updated_at,
    set_assets,
)


def _overview_metric(label: str, value: float, color) -> ft.Control:
    return ft.Column(
        [
            ft.Text(label, size=12, color=MUTED_COLOR),
            ft.Text(
                format_money(value),
                size=18,
                weight=ft.FontWeight.W_600,
                color=color,
                font_family=NUM_FONT,
            ),
        ],
        spacing=2,
        expand=True,
    )


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)

    base_assets = get_assets()
    updated_at = get_assets_updated_at()
    assets = calculate_current_assets(bills, base_assets, updated_at)
    total_assets = round(sum(assets.values()), 2)

    now = datetime.now()
    month_label = now.strftime("%Y年%m月")
    month_prefix = now.strftime("%Y-%m")
    if bills is not None and not bills.empty:
        month_bills = bills[
            bills["trade_time"].astype(str).str.startswith(month_prefix)
        ]
    else:
        month_bills = bills
    if month_bills is not None and not month_bills.empty:
        m_amounts = pd.to_numeric(
            month_bills["amount"], errors="coerce"
        ).fillna(0.0)
        month_income = float(
            m_amounts[month_bills["income_expense"] == "收入"].sum()
        )
        month_expense = float(
            m_amounts[month_bills["income_expense"] == "支出"].sum()
        )
        month_count = len(month_bills)
    else:
        month_income = 0.0
        month_expense = 0.0
        month_count = 0
    month_net = month_income - month_expense
    net_color = INCOME_COLOR if month_net >= 0 else EXPENSE_COLOR

    overview_card = ft.Container(
        padding=16,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            f"本月概况 · {month_label}",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Container(expand=True),
                        ft.Text(
                            f"共 {month_count} 笔", size=12, color=MUTED_COLOR
                        ),
                    ],
                ),
                ft.Row(
                    [
                        _overview_metric("收入", month_income, INCOME_COLOR),
                        _overview_metric("支出", month_expense, EXPENSE_COLOR),
                        _overview_metric("结余", month_net, net_color),
                    ],
                    spacing=8,
                ),
            ],
            spacing=10,
        ),
    )

    def go(key: str) -> None:
        if state.navigate is not None:
            state.navigate(key)

    def edit_assets(e=None) -> None:
        values = calculate_current_assets(
            bills, get_assets(), get_assets_updated_at()
        )
        wechat_field = ft.TextField(
            label="微信资产（元）",
            value=f"{values['wechat_assets']:.2f}",
            autofocus=True,
        )
        alipay_field = ft.TextField(
            label="支付宝资产（元）",
            value=f"{values['alipay_assets']:.2f}",
        )
        other_field = ft.TextField(
            label="其他资产（元）",
            value=f"{values['other_assets']:.2f}",
        )
        error_text = ft.Text("", size=11, color=ft.Colors.RED)

        def close(e=None) -> None:
            page.pop_dialog()
            page.update()

        def save(e=None) -> None:
            try:
                parsed = {
                    "wechat_assets": float((wechat_field.value or "").strip()),
                    "alipay_assets": float((alipay_field.value or "").strip()),
                    "other_assets": float((other_field.value or "").strip()),
                }
            except ValueError:
                error_text.value = "请输入有效数字"
                page.update()
                return

            if any(value < 0 for value in parsed.values()):
                error_text.value = "资产不能为负数"
                page.update()
                return

            set_assets(**parsed)
            page.pop_dialog()
            page.update()
            if state.navigate is not None:
                state.navigate("home")

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("设置资产"),
                content=ft.Column(
                    [
                        wechat_field,
                        alipay_field,
                        other_field,
                        error_text,
                        ft.Text(
                            "保存后，交易时间晚于保存时间的账单会自动增减"
                            "对应资产；更早的账单只影响统计。",
                            size=11,
                            color=ft.Colors.GREY,
                        ),
                    ],
                    spacing=12,
                ),
                actions=[
                    ft.TextButton("取消", on_click=close),
                    ft.FilledButton("保存", on_click=save),
                ],
            )
        )

    return ft.Column(
        [
            app_header(
                page,
                "钱寻迹",
                on_menu=lambda e: go("mine"),
                on_search=lambda e: go("bills"),
            ),
            ft.Container(
                padding=ft.Padding(left=16, top=16, right=16, bottom=24),
                content=ft.Column(
                    [
                        finance_summary_card(
                            total_assets=total_assets,
                            wechat_assets=assets["wechat_assets"],
                            alipay_assets=assets["alipay_assets"],
                            other_assets=assets["other_assets"],
                            calibration_time=updated_at,
                            on_edit=edit_assets,
                        ),
                        overview_card,
                        ft.ResponsiveRow(
                            [
                                quick_action_card(
                                    "账单导入", ft.Icons.UPLOAD_FILE,
                                    BLUE_WEAK, BLUE,
                                    lambda e: go("upload"),
                                ),
                                quick_action_card(
                                    "账单明细", ft.Icons.RECEIPT_LONG,
                                    TEAL_WEAK, TEAL,
                                    lambda e: go("bills"),
                                ),
                                quick_action_card(
                                    "统计分析", ft.Icons.BAR_CHART,
                                    GOLD_WEAK, GOLD,
                                    lambda e: go("stats"),
                                ),
                                quick_action_card(
                                    "AI分析", ft.Icons.SMART_TOY,
                                    PURPLE_WEAK, PURPLE,
                                    lambda e: go("ai"),
                                ),
                            ],
                            spacing=12,
                            run_spacing=12,
                        ),
                    ],
                    spacing=16,
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=0,
    )