from __future__ import annotations

import flet as ft
import pandas as pd

from core.classifier.categories import (
    EXPENSE_CATEGORY_ORDER,
    INCOME_CATEGORY_ORDER,
)
from database.db_manager import DBManager
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    NUM_FONT,
    PRIMARY,
    RADIUS_CARD,
    RADIUS_INPUT,
    SHADOW_SOFT,
    SURFACE,
    TEXT_PRIMARY,
    AppState,
    bill_row,
    empty_state,
    format_money,
    load_bills,
    page_title,
)

ROW_HEIGHT = 60
DELETE_WIDTH = 72
DELETE_COLOR = "#E74C3C"

ALL = "全部"
MANUAL = "手动记账"
PLATFORM_CHOICES = ["微信", "支付宝", MANUAL]
TIME_GROUPS = ["年", "月", "日"]
CATEGORY_CHOICES = [
    ALL,
    *dict.fromkeys(list(EXPENSE_CATEGORY_ORDER) + list(INCOME_CATEGORY_ORDER)),
]


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def _group_title(group: str, key: str) -> str:
    if group == "年":
        return f"{key}年"
    if group == "月":
        return f"{key[:4]}年{int(key[5:7])}月"
    return key


def build(page: ft.Page, state: AppState) -> ft.Control:
    selected = {"time_group": None, "platform": ALL, "category": ALL}
    active = {"key": ""}
    expanded: dict[str, bool] = {}

    count_text = ft.Text("", size=12, color=MUTED_COLOR)
    status_text = ft.Text("", size=12, color=MUTED_COLOR)
    results = ft.Column(spacing=8)

    search_field = ft.TextField(
        hint_text="搜索对方 / 商品 / 备注",
        prefix_icon=ft.Icons.SEARCH,
        dense=True,
        border=ft.NoInputBorder(),
        filled=True,
        fill_color=SURFACE,
        content_padding=ft.Padding(left=12, top=8, right=12, bottom=8),
        text_size=14,
        on_change=lambda e: refresh(),
        expand=True,
    )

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
            bgcolor=SURFACE,
            padding=ft.Padding(left=10, top=10, right=10, bottom=10),
            border_radius=RADIUS_CARD,
            shadow=SHADOW_SOFT,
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

    def _group_label() -> str:
        group = selected["time_group"]
        return f"按{group}"

    def update_labels() -> None:
        time_text.value = (
            _group_label() if selected["time_group"] else "时间"
        )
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
        time_text.color = (
            PRIMARY if selected["time_group"] else TEXT_PRIMARY
        )
        platform_text.color = (
            PRIMARY if selected["platform"] != ALL else TEXT_PRIMARY
        )
        category_text.color = (
            PRIMARY if selected["category"] != ALL else TEXT_PRIMARY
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

    def _group_summary(df) -> tuple[int, float, float, float]:
        amounts = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
        income = float(amounts[df["income_expense"] == "收入"].sum())
        expense = float(amounts[df["income_expense"] == "支出"].sum())
        return len(df), income, expense, income - expense

    def _filter_summary() -> str:
        parts: list[str] = []
        if selected["platform"] != ALL:
            parts.append(f"平台 {selected['platform']}")
        if selected["category"] != ALL:
            parts.append(f"分类 {selected['category']}")
        keyword = (search_field.value or "").strip()
        if keyword:
            parts.append(f"搜索「{keyword}」")
        return " ｜ ".join(parts)

    def _stat(label: str, value: float, color) -> ft.Control:
        return ft.Row(
            [
                ft.Text(label, size=12, color=MUTED_COLOR),
                ft.Text(
                    format_money(value),
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=color,
                    font_family=NUM_FONT,
                ),
            ],
            spacing=3,
        )

    def group_header(
        title: str, df, gkey: str, bills_col: ft.Column
    ) -> ft.Control:
        count, income, expense, net = _group_summary(df)
        net_color = INCOME_COLOR if net >= 0 else EXPENSE_COLOR
        tri = ft.Icon(
            ft.Icons.ARROW_DROP_DOWN
            if bills_col.visible
            else ft.Icons.ARROW_DROP_UP,
            size=36,
            color=MUTED_COLOR,
        )

        def toggle_group(e=None) -> None:
            bills_col.visible = not bills_col.visible
            tri.icon = (
                ft.Icons.ARROW_DROP_DOWN
                if bills_col.visible
                else ft.Icons.ARROW_DROP_UP
            )
            expanded[gkey] = bills_col.visible
            page.update()

        info: list[ft.Control] = [
            ft.Row(
                [
                    ft.Text(
                        title,
                        size=13,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Container(expand=True),
                    ft.Text(
                        f"共 {count} 笔", size=12, color=MUTED_COLOR
                    ),
                ],
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        ]
        filter_info = _filter_summary()
        if filter_info:
            info.append(
                ft.Text(
                    f"筛选：{filter_info}", size=12, color=MUTED_COLOR
                )
            )
        info.append(
            ft.Row(
                [
                    _stat("收入", income, INCOME_COLOR),
                    _stat("支出", expense, EXPENSE_COLOR),
                    _stat("净额", net, net_color),
                ],
                spacing=14,
            )
        )
        return ft.Container(
            on_click=toggle_group,
            bgcolor=SURFACE,
            border_radius=RADIUS_CARD,
            padding=ft.Padding(left=12, top=8, right=12, bottom=8),
            shadow=SHADOW_SOFT,
            content=ft.Row(
                [
                    ft.Container(
                        expand=True, content=ft.Column(info, spacing=4)
                    ),
                    ft.Container(
                        alignment=ft.Alignment.CENTER,
                        padding=ft.Padding(
                            left=10, top=0, right=0, bottom=0
                        ),
                        content=tri,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    def render_bills(bills) -> list[ft.Control]:
        if bills.empty:
            return [
                empty_state(
                    "没有匹配的账单，试试更换关键词或筛选条件",
                    icon=ft.Icons.SEARCH_OFF,
                )
            ]

        data = bills.sort_values("trade_time", ascending=False)
        group = selected["time_group"]
        if not group:
            gkey = "all"
            bills_col = ft.Column(
                [bill_swipe_row(row) for _, row in data.iterrows()],
                spacing=6,
                visible=expanded.get(gkey, False),
            )
            return [
                group_header("全部账单", data, gkey, bills_col),
                bills_col,
            ]

        times = data["trade_time"].astype(str)
        if group == "年":
            data = data.assign(_group=times.str.slice(0, 4))
        elif group == "月":
            data = data.assign(_group=times.str.slice(0, 7))
        else:
            data = data.assign(_group=times.str.slice(0, 10))

        controls: list[ft.Control] = []
        for key in sorted(data["_group"].unique(), reverse=True):
            group_df = data[data["_group"] == key]
            gkey = f"{group}:{key}"
            bills_col = ft.Column(
                [bill_swipe_row(row) for _, row in group_df.iterrows()],
                spacing=6,
                visible=expanded.get(gkey, False),
            )
            controls.append(
                group_header(
                    _group_title(group, key), group_df, gkey, bills_col
                )
            )
            controls.append(bills_col)
        return controls

    def refresh(e=None) -> None:
        platform = (
            None
            if selected["platform"] in (ALL, MANUAL)
            else selected["platform"]
        )
        keyword = (search_field.value or "").strip() or None
        bills = load_bills(
            state.db_path, platform=platform, keyword=keyword
        )
        if selected["platform"] == MANUAL:
            bills = bills[~bills["platform"].isin(["微信", "支付宝"])]
        if selected["category"] != ALL:
            bills = bills[bills["category"] == selected["category"]]

        results.controls = render_bills(bills)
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

    def _option_row(
        label: str,
        selected_flag: bool,
        on_click,
        size: int = 14,
    ) -> ft.Control:
        return ft.Container(
            on_click=on_click,
            padding=ft.Padding(left=8, top=10, right=8, bottom=10),
            content=ft.Row(
                [
                    ft.Text(label, size=size, color=TEXT_PRIMARY),
                    ft.Container(expand=True),
                    ft.Icon(
                        ft.Icons.CHECK,
                        size=16,
                        color=PRIMARY,
                        visible=selected_flag,
                    ),
                ],
            ),
        )

    def build_time_panel() -> ft.Control:
        def pick(value: str) -> None:
            selected["time_group"] = (
                None if selected["time_group"] == value else value
            )
            close_panel()
            refresh()

        return ft.Column(
            [
                _option_row(
                    value,
                    selected["time_group"] == value,
                    lambda e, v=value: pick(v),
                )
                for value in TIME_GROUPS
            ],
            spacing=0,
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
                _option_row(
                    value,
                    selected["platform"] == value,
                    lambda e, v=value: pick(v),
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
        bgcolor=SURFACE,
        padding=ft.Padding(left=4, top=10, right=4, bottom=10),
        shadow=SHADOW_SOFT,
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
            ft.Row(
                [
                    page_title(
                        "账单明细", "搜索 / 时间 / 平台 / 分类筛选"
                    ),
                    search_field,
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
    else:
        header_controls.append(
            ft.Row([search_field], spacing=8)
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