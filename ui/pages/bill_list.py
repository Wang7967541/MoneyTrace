from __future__ import annotations

import calendar

import flet as ft

from core.classifier.categories import (
    EXPENSE_CATEGORY_ORDER,
    INCOME_CATEGORY_ORDER,
)
from database.db_manager import DBManager
from ui.components.common import (
    MUTED_COLOR,
    TEXT_PRIMARY,
    AppState,
    bill_row,
    empty_state,
    load_bills,
    page_title,
)

ROW_HEIGHT = 60
DELETE_WIDTH = 72
DELETE_COLOR = "#E74C3C"

ALL = "全部"
MANUAL = "手动记账"
PLATFORM_CHOICES = ["微信", "支付宝", MANUAL]
YEAR_CHOICES = [str(year) for year in range(2020, 2031)]
CATEGORY_CHOICES = [
    ALL,
    *dict.fromkeys(list(EXPENSE_CATEGORY_ORDER) + list(INCOME_CATEGORY_ORDER)),
]


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def build(page: ft.Page, state: AppState) -> ft.Control:
    selected = {
        "year": ALL,
        "month": ALL,
        "day": ALL,
        "platform": ALL,
        "category": ALL,
    }
    active = {"key": ""}

    count_text = ft.Text("", size=12, color=MUTED_COLOR)
    status_text = ft.Text("", size=12, color=MUTED_COLOR)
    results = ft.Column(spacing=8)

    time_text = ft.Text("时间", size=13, color=TEXT_PRIMARY)
    time_icon = ft.Icon(ft.Icons.ARROW_DROP_DOWN, size=18, color=MUTED_COLOR)
    platform_text = ft.Text("平台", size=13, color=TEXT_PRIMARY)
    platform_icon = ft.Icon(
        ft.Icons.ARROW_DROP_DOWN, size=18, color=MUTED_COLOR
    )
    category_text = ft.Text("分类", size=13, color=TEXT_PRIMARY)
    category_icon = ft.Icon(
        ft.Icons.ARROW_DROP_DOWN, size=18, color=MUTED_COLOR
    )

    def make_panel_inner() -> ft.Container:
        return ft.Container(
            visible=False,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=10, top=10, right=10, bottom=10),
            border_radius=10,
            content=None,
        )

    time_inner = make_panel_inner()
    platform_inner = make_panel_inner()
    category_inner = make_panel_inner()
    panel_inners = {
        "time": time_inner,
        "platform": platform_inner,
        "category": category_inner,
    }
    panel_row = ft.Row(
        [
            ft.Container(time_inner, expand=1),
            ft.Container(platform_inner, expand=1),
            ft.Container(category_inner, expand=1),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.END,
    )

    def _time_range():
        year = selected["year"]
        month = selected["month"]
        day = selected["day"]
        if year == ALL:
            return None, None
        if month == ALL:
            return f"{year}-01-01", f"{year}-12-31"
        last_day = calendar.monthrange(int(year), int(month))[1]
        if day == ALL:
            return (
                f"{year}-{int(month):02d}-01",
                f"{year}-{int(month):02d}-{last_day:02d}",
            )
        return (
            f"{year}-{int(month):02d}-{int(day):02d}",
            f"{year}-{int(month):02d}-{int(day):02d}",
        )

    def _time_label() -> str:
        if selected["year"] == ALL:
            return "时间"
        parts = [selected["year"]]
        if selected["month"] != ALL:
            parts.append(f"{int(selected['month']):02d}月")
            if selected["day"] != ALL:
                parts.append(f"{int(selected['day']):02d}日")
        return "-".join(parts)

    def update_labels() -> None:
        time_text.value = _time_label()
        platform_text.value = (
            selected["platform"]
            if selected["platform"] != ALL
            else "平台"
        )
        category_text.value = (
            selected["category"]
            if selected["category"] != ALL
            else "分类"
        )
        time_icon.icon = (
            ft.Icons.ARROW_DROP_UP
            if active["key"] == "time"
            else ft.Icons.ARROW_DROP_DOWN
        )
        platform_icon.icon = (
            ft.Icons.ARROW_DROP_UP
            if active["key"] == "platform"
            else ft.Icons.ARROW_DROP_DOWN
        )
        category_icon.icon = (
            ft.Icons.ARROW_DROP_UP
            if active["key"] == "category"
            else ft.Icons.ARROW_DROP_DOWN
        )

    def refresh(e=None) -> None:
        start, end = _time_range()
        platform = (
            None
            if selected["platform"] in (ALL, MANUAL)
            else selected["platform"]
        )
        bills = load_bills(
            state.db_path,
            start_date=start,
            end_date=end,
            platform=platform,
        )
        if selected["platform"] == MANUAL:
            bills = bills[~bills["platform"].isin(["微信", "支付宝"])]
        if selected["category"] != ALL:
            bills = bills[bills["category"] == selected["category"]]

        results.controls = (
            [bill_swipe_row(row) for _, row in bills.iterrows()]
            if not bills.empty
            else [empty_state("没有匹配的账单", icon=ft.Icons.SEARCH_OFF)]
        )
        count_text.value = f"共 {len(bills)} 条"
        update_labels()
        page.update()

    def close_panel() -> None:
        active["key"] = ""
        for box in panel_inners.values():
            box.visible = False
        update_labels()

    def toggle(key: str) -> None:
        if active["key"] == key:
            close_panel()
        else:
            active["key"] = key
            for name, box in panel_inners.items():
                box.visible = name == key
            panel_inners[key].content = build_panel(key)
            update_labels()
        page.update()

    def build_panel(key: str) -> ft.Control:
        if key == "time":
            return build_time_panel()
        if key == "platform":
            return build_platform_panel()
        return build_category_panel()

    def build_time_panel() -> ft.Control:
        year_dd = ft.Dropdown(
            label="年",
            value=selected["year"],
            options=[
                ft.DropdownOption(key=ALL, text=ALL),
                *[ft.DropdownOption(key=y, text=y) for y in YEAR_CHOICES],
            ],
            dense=True,
        )
        month_dd = ft.Dropdown(
            label="月",
            value=selected["month"],
            options=[
                ft.DropdownOption(key=ALL, text=ALL),
                *[
                    ft.DropdownOption(key=str(m), text=f"{m}月")
                    for m in range(1, 13)
                ],
            ],
            dense=True,
        )
        day_dd = ft.Dropdown(
            label="日",
            value=selected["day"],
            options=[
                ft.DropdownOption(key=ALL, text=ALL),
                *[
                    ft.DropdownOption(key=str(d), text=f"{d}日")
                    for d in range(1, 32)
                ],
            ],
            dense=True,
        )

        def apply(e=None) -> None:
            selected["year"] = year_dd.value or ALL
            selected["month"] = month_dd.value or ALL
            selected["day"] = day_dd.value or ALL
            close_panel()
            refresh()

        return ft.Column(
            [
                year_dd,
                month_dd,
                day_dd,
                ft.FilledButton("应用", on_click=apply, height=36),
            ],
            spacing=8,
        )

    def build_platform_panel() -> ft.Control:
        def pick(value: str) -> None:
            selected["platform"] = (
                ALL if selected["platform"] == value else value
            )
            close_panel()
            refresh()

        return ft.Column(
            [
                ft.Container(
                    on_click=lambda e, v=value: pick(v),
                    padding=ft.Padding(
                        left=8, top=10, right=8, bottom=10
                    ),
                    content=ft.Row(
                        [
                            ft.Text(value, size=14, color=TEXT_PRIMARY),
                            ft.Container(expand=True),
                            ft.Icon(
                                ft.Icons.CHECK,
                                size=16,
                                color=ft.Colors.GREEN,
                                visible=selected["platform"] == value,
                            ),
                        ],
                    ),
                )
                for value in PLATFORM_CHOICES
            ],
            spacing=0,
        )

    def build_category_panel() -> ft.Control:
        def pick(value: str) -> None:
            selected["category"] = value
            close_panel()
            refresh()

        return ft.Column(
            [
                ft.Container(
                    on_click=lambda e, v=value: pick(v),
                    padding=ft.Padding(
                        left=8, top=8, right=8, bottom=8
                    ),
                    content=ft.Text(value, size=13, color=TEXT_PRIMARY),
                )
                for value in CATEGORY_CHOICES
            ],
            spacing=0,
            height=240,
            scroll=ft.ScrollMode.AUTO,
        )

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
        avail = max(260, _page_width(page) - 40)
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

    def filter_button(
        text: ft.Text, icon: ft.Icon, key: str
    ) -> ft.Control:
        return ft.Container(
            expand=True,
            on_click=lambda e: toggle(key),
            content=ft.Row(
                [text, icon],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=4,
            ),
        )

    filter_bar = ft.Container(
        bgcolor=ft.Colors.WHITE,
        padding=ft.Padding(left=4, top=10, right=4, bottom=10),
        shadow=ft.BoxShadow(
            blur_radius=8,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
            offset=ft.Offset(0, -2),
        ),
        content=ft.Row(
            [
                filter_button(time_text, time_icon, "time"),
                filter_button(platform_text, platform_icon, "platform"),
                filter_button(category_text, category_icon, "category"),
            ],
            spacing=0,
        ),
    )

    refresh()

    header_controls: list[ft.Control] = []
    if _page_width(page) >= 900:
        header_controls.append(
            page_title("账单明细", "按时间、平台、分类筛选")
        )

    return ft.Column(
        [
            *header_controls,
            ft.Column(
                [count_text, status_text, results],
                expand=True,
                scroll=ft.ScrollMode.ADAPTIVE,
                spacing=8,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            panel_row,
            filter_bar,
        ],
        expand=True,
        spacing=0,
    )