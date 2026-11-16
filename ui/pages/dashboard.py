from __future__ import annotations

import flet as ft

from service.assets_service import calculate_current_assets
from service.stats_service import monthly_summary, summarize
from ui.components.common import (
    AppState,
    app_header,
    finance_summary_card,
    load_bills,
    quick_action_card,
)
from utils.user_settings import (
    get_assets,
    get_assets_updated_at,
    set_assets,
)


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)
    summary = summarize(bills)
    monthly = monthly_summary(bills)

    base_assets = get_assets()
    updated_at = get_assets_updated_at()
    assets = calculate_current_assets(bills, base_assets, updated_at)
    total_assets = round(sum(assets.values()), 2)

    if not monthly.empty:
        latest_month = str(monthly["month"].max())
        latest_row = monthly[monthly["month"] == latest_month].iloc[0]
        month_expense = float(latest_row["expense"])
        month_income = float(latest_row["income"])
    else:
        month_expense = 0.0
        month_income = 0.0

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
                            expense=month_expense,
                            income=month_income,
                            on_edit=edit_assets,
                        ),
                        ft.ResponsiveRow(
                            [
                                quick_action_card(
                                    "记一笔", ft.Icons.ADD,
                                    ft.Colors.BLUE_100, ft.Colors.BLUE,
                                    lambda e: go("upload"),
                                ),
                                quick_action_card(
                                    "账单明细", ft.Icons.RECEIPT_LONG,
                                    ft.Colors.GREEN_100, ft.Colors.GREEN,
                                    lambda e: go("bills"),
                                ),
                                quick_action_card(
                                    "统计分析", ft.Icons.BAR_CHART,
                                    ft.Colors.AMBER_100, ft.Colors.AMBER,
                                    lambda e: go("stats"),
                                ),
                                quick_action_card(
                                    "AI分析", ft.Icons.SMART_TOY,
                                    ft.Colors.PURPLE_100, ft.Colors.PURPLE,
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