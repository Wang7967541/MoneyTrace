from __future__ import annotations

import flet as ft

from database.db_manager import DBManager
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

ROW_HEIGHT = 60
DELETE_WIDTH = 72
DELETE_COLOR = "#E74C3C"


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
    status_text = ft.Text("", size=12, color=MUTED_COLOR)
    results = ft.Column(spacing=8)

    def refresh(e=None) -> None:
        bills = load_bills(
            state.db_path,
            platform=PLATFORM_FILTERS.get(platform_dropdown.value),
            income_expense=INCOME_FILTERS.get(income_dropdown.value),
            keyword=(keyword_field.value or "").strip() or None,
        )
        results.controls = (
            [bill_swipe_row(row) for _, row in bills.iterrows()]
            if not bills.empty
            else [empty_state("没有匹配的账单", icon=ft.Icons.SEARCH_OFF)]
        )
        count_text.value = f"共 {len(bills)} 条"
        page.update()

    def do_delete(row) -> None:
        page.pop_dialog()
        try:
            with DBManager(state.db_path) as db:
                db.init_table()
                deleted = db.delete_bill(
                    str(row.get("transaction_id") or "")
                )
        except Exception as exc:
            status_text.value = f"删除失败：{exc}"
            status_text.color = ft.Colors.RED
        else:
            status_text.value = (
                "已删除该笔账单" if deleted else "账单不存在或已删除"
            )
            status_text.color = MUTED_COLOR
            refresh()
        page.update()

    def ask_delete(row) -> None:
        def cancel(e=None) -> None:
            page.pop_dialog()
            page.update()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("是否删除该笔账单？"),
                content=ft.Text(
                    "删除后该笔账单将从正式账单中移除，并影响统计与资产。",
                    size=13,
                ),
                on_dismiss=lambda e: page.update(),
                actions=[
                    ft.TextButton("否", on_click=cancel),
                    ft.FilledButton(
                        "是",
                        on_click=lambda e: do_delete(row),
                        style=ft.ButtonStyle(
                            bgcolor=DELETE_COLOR,
                            color=ft.Colors.WHITE,
                        ),
                    ),
                ],
            )
        )

    def bill_swipe_row(row) -> ft.Control:
        avail = max(260, (page.width or 400) - 40)
        card = ft.Container(width=avail, content=bill_row(row))
        delete_btn = ft.Container(
            width=DELETE_WIDTH,
            height=ROW_HEIGHT,
            bgcolor=DELETE_COLOR,
            alignment=ft.Alignment.CENTER,
            on_click=lambda e: ask_delete(row),
            content=ft.Text("删除", size=12, color=ft.Colors.WHITE),
        )
        scroller = ft.Row(
            [card, delete_btn],
            spacing=0,
            height=ROW_HEIGHT,
            scroll=ft.ScrollMode.HIDDEN,
        )
        return ft.Container(
            width=avail,
            height=ROW_HEIGHT,
            content=scroller,
        )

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
            status_text,
            results,
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=12,
    )