from __future__ import annotations

import flet as ft

from ui.components.common import (
    INCOME_FILTERS,
    MUTED_COLOR,
    PLATFORM_FILTERS,
    AppState,
    bill_row,
    empty_state,
    load_bills,
    page_title,
)


def build(page: ft.Page, state: AppState) -> ft.Control:
    platform_dropdown = ft.Dropdown(
        label="平台",
        value="全部",
        options=[
            ft.DropdownOption(key=name, text=name) for name in PLATFORM_FILTERS
        ],
        dense=True,
    )
    income_dropdown = ft.Dropdown(
        label="类型",
        value="全部",
        options=[
            ft.DropdownOption(key=name, text=name) for name in INCOME_FILTERS
        ],
        dense=True,
    )
    keyword_field = ft.TextField(
        label="关键字",
        hint_text="对方 / 商品 / 备注",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        on_submit=lambda e: refresh(),
    )

    count_text = ft.Text("", size=12, color=MUTED_COLOR)
    results = ft.Column(spacing=8)

    def refresh(e=None) -> None:
        bills = load_bills(
            state.db_path,
            platform=PLATFORM_FILTERS.get(platform_dropdown.value),
            income_expense=INCOME_FILTERS.get(income_dropdown.value),
            keyword=(keyword_field.value or "").strip() or None,
        )
        results.controls = (
            [bill_row(row) for _, row in bills.iterrows()]
            if not bills.empty
            else [empty_state("没有匹配的账单", icon=ft.Icons.SEARCH_OFF)]
        )
        count_text.value = f"共 {len(bills)} 条"
        page.update()

    search_button = ft.FilledButton(
        "筛选",
        icon=ft.Icons.FILTER_ALT,
        on_click=refresh,
        height=44,
    )

    filters = ft.ResponsiveRow(
        [
            ft.Container(platform_dropdown, col={"xs": 6, "md": 2}),
            ft.Container(income_dropdown, col={"xs": 6, "md": 2}),
            ft.Container(keyword_field, col={"xs": 12, "md": 5}),
            ft.Container(search_button, col={"xs": 12, "md": 2}),
        ],
        spacing=12,
        run_spacing=12,
    )

    refresh()

    return ft.Column(
        [
            page_title("账单明细", "按平台、收支类型和关键字筛选"),
            filters,
            count_text,
            results,
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=12,
    )