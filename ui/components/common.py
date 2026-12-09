from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft
import pandas as pd

from database.db_manager import DBManager, DEFAULT_DB_PATH

PAGE_BG = "#F7F9FA"
TEXT_PRIMARY = "#1A1A1A"
TEXT_SECONDARY = "#9CA3AF"
BRAND_START = "#2DD4BF"
BRAND_END = "#3B82F6"
WARM_GOLD = "#E8A33D"
WARM_GOLD_LIGHT = "#F7C873"
CARD_BG = ft.Colors.WHITE

INCOME_COLOR = ft.Colors.GREEN
EXPENSE_COLOR = ft.Colors.RED
MUTED_COLOR = TEXT_SECONDARY
ACCENT_COLOR = ft.Colors.GREEN

PLATFORM_FILTERS: dict[str, str | None] = {
    "全部": None,
    "微信": "微信",
    "支付宝": "支付宝",
}

INCOME_FILTERS: dict[str, str | None] = {
    "全部": None,
    "收入": "收入",
    "支出": "支出",
}

PLATFORM_OPTIONS = [
    ("wechat", "微信"),
    ("alipay", "支付宝"),
]


@dataclass
class AppState:
    db_path: str = DEFAULT_DB_PATH
    navigate: Callable[[str], None] | None = None



def load_bills(db_path: str = DEFAULT_DB_PATH, **filters) -> pd.DataFrame:
    with DBManager(db_path) as db:
        db.init_table()
        return db.query_bills(**filters)


def format_money(value) -> str:
    return f"¥{float(value):,.2f}"


def format_signed_money(value, income_expense: str) -> str:
    sign = "+" if income_expense == "收入" else "-"
    return f"{sign}{format_money(value)}"


def page_title(title: str, subtitle: str = "") -> ft.Control:
    controls: list[ft.Control] = [
        ft.Text(title, size=24, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
    ]
    if subtitle:
        controls.append(ft.Text(subtitle, size=12, color=MUTED_COLOR))
    return ft.Column(controls, spacing=2)


def section_title(text: str) -> ft.Control:
    return ft.Text(
        text, size=16, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY
    )


def app_header(
    page: ft.Page,
    title: str,
    on_menu: Callable | None = None,
    on_search: Callable | None = None,
) -> ft.Control:
    """移动端风格顶部栏：菜单 / 居中标题 / 搜索。"""
    return ft.Container(
        height=56,
        padding=ft.Padding(left=4, top=0, right=4, bottom=0),
        bgcolor=ft.Colors.WHITE,
        content=ft.Row(
            [
                ft.IconButton(
                    ft.Icons.MENU, icon_color=TEXT_PRIMARY, on_click=on_menu
                ),
                ft.Text(
                    title,
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                    expand=True,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.IconButton(
                    ft.Icons.SEARCH, icon_color=TEXT_PRIMARY, on_click=on_search
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def finance_summary_card(
    total_assets: float,
    wechat_assets: float,
    alipay_assets: float,
    other_assets: float,
    calibration_time: str = "",
    on_edit: Callable | None = None,
) -> ft.Control:
    """青绿到蓝色的渐变财务摘要卡。"""
    white_80 = ft.Colors.with_opacity(0.8, ft.Colors.WHITE)
    white_18 = ft.Colors.with_opacity(0.18, ft.Colors.WHITE)

    return ft.Container(
        border_radius=24,
        padding=20,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[BRAND_START, BRAND_END],
        ),
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text("总资产", size=12, color=white_80),
                        ft.Row(
                            [
                                ft.Text(
                                    format_money(total_assets),
                                    size=28,
                                    weight=ft.FontWeight.BOLD,
                                    color=ft.Colors.WHITE,
                                ),
                                ft.IconButton(
                                    ft.Icons.EDIT,
                                    icon_size=16,
                                    icon_color=ft.Colors.WHITE,
                                    on_click=on_edit,
                                ),
                            ],
                            spacing=4,
                        ),
                        ft.Row(
                            [
                                _asset_metric("微信资产", wechat_assets, on_edit),
                                _asset_metric("支付宝资产", alipay_assets, on_edit),
                            ],
                            spacing=8,
                        ),
                        ft.Row(
                            [
                                _asset_metric("其他资产", other_assets, on_edit),
                                _calibration_metric(calibration_time),
                            ],
                            spacing=8,
                        ),
                    ],
                    spacing=12,
                    expand=True,
                ),
                ft.Container(
                    width=72,
                    height=72,
                    border_radius=36,
                    bgcolor=white_18,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(
                        ft.Icons.ACCOUNT_BALANCE_WALLET,
                        color=ft.Colors.WHITE,
                        size=34,
                    ),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _asset_metric(label: str, value: float, on_click=None) -> ft.Control:
    return ft.Container(
        expand=True,
        on_click=on_click,
        content=ft.Column(
            [
                ft.Text(
                    label,
                    size=10,
                    color=ft.Colors.with_opacity(0.8, ft.Colors.WHITE),
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    format_money(value),
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.WHITE,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=2,
        ),
    )


def _calibration_metric(value: str) -> ft.Control:
    display = value.replace(" ", "\n", 1) if value else "未校准"
    return ft.Container(
        expand=True,
        content=ft.Column(
            [
                ft.Text(
                    "校准时间",
                    size=10,
                    color=ft.Colors.with_opacity(0.8, ft.Colors.WHITE),
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    display,
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.WHITE,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=2,
        ),
    )


def quick_action_card(
    title: str,
    icon: ft.IconData,
    icon_bgcolor,
    icon_color,
    on_click: Callable | None = None,
) -> ft.Control:
    """2×2 快捷入口卡片。"""
    return ft.Container(
        col={"xs": 6, "md": 6},
        bgcolor=CARD_BG,
        border_radius=16,
        padding=20,
        on_click=on_click,
        shadow=ft.BoxShadow(
            blur_radius=10,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        ),
        content=ft.Column(
            [
                ft.Container(
                    width=44,
                    height=44,
                    border_radius=12,
                    bgcolor=icon_bgcolor,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(icon, color=icon_color, size=22),
                ),
                ft.Text(
                    title,
                    size=14,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_PRIMARY,
                ),
            ],
            spacing=12,
        ),
    )


def empty_state(
    text: str, icon: ft.IconData = ft.Icons.INBOX
) -> ft.Control:
    return ft.Container(
        padding=28,
        border_radius=16,
        bgcolor=ft.Colors.WHITE,
        content=ft.Column(
            [
                ft.Icon(icon, size=28, color=MUTED_COLOR),
                ft.Text(
                    text,
                    size=12,
                    color=MUTED_COLOR,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def metric_card(
    title: str,
    value: str,
    icon: ft.IconData,
    color,
    subtitle: str = "",
) -> ft.Control:
    details: list[ft.Control] = [
        ft.Text(value, size=20, weight=ft.FontWeight.BOLD, color=color),
    ]
    if subtitle:
        details.append(ft.Text(subtitle, size=11, color=MUTED_COLOR))

    return ft.Container(
        col={"xs": 6, "md": 3},
        content=ft.Card(
            elevation=1,
            bgcolor=ft.Colors.WHITE,
            content=ft.Container(
                padding=14,
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Icon(icon, size=16, color=color),
                                ft.Text(title, size=12, color=MUTED_COLOR),
                            ],
                            spacing=6,
                        ),
                        *details,
                    ],
                    spacing=6,
                ),
            ),
        ),
    )


def bill_row(row: pd.Series) -> ft.Control:
    income_expense = str(row.get("income_expense") or "")
    is_income = income_expense == "收入"
    color = INCOME_COLOR if is_income else EXPENSE_COLOR

    counterparty = str(row.get("counterparty") or "").strip() or "未知对方"
    trade_time = str(row.get("trade_time") or "")
    trade_type = str(row.get("trade_type") or "")
    goods = str(row.get("goods_description") or "").strip()
    platform = str(row.get("platform") or "")
    category = str(row.get("category") or "").strip()

    detail_parts = [trade_time, trade_type]
    if goods and goods != counterparty:
        detail_parts.append(goods)

    return ft.Container(
        padding=12,
        border_radius=14,
        bgcolor=ft.Colors.WHITE,
        shadow=ft.BoxShadow(
            blur_radius=8,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.05, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        ),
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            counterparty,
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_PRIMARY,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Text(
                            " · ".join(part for part in detail_parts if part),
                            size=11,
                            color=MUTED_COLOR,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Column(
                    [
                        ft.Text(
                            format_signed_money(
                                row.get("amount", 0), income_expense
                            ),
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=color,
                        ),
                        ft.Text(
                            " · ".join(
                                part for part in (platform, category) if part
                            ),
                            size=11,
                            color=MUTED_COLOR,
                        ),
                    ],
                    spacing=2,
                    horizontal_alignment=ft.CrossAxisAlignment.END,
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )