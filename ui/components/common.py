from __future__ import annotations

from dataclasses import dataclass

import flet as ft
import pandas as pd

from database.db_manager import DBManager, DEFAULT_DB_PATH

INCOME_COLOR = ft.Colors.GREEN
EXPENSE_COLOR = ft.Colors.RED
MUTED_COLOR = ft.Colors.GREY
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
        ft.Text(title, size=24, weight=ft.FontWeight.BOLD),
    ]
    if subtitle:
        controls.append(ft.Text(subtitle, size=12, color=MUTED_COLOR))
    return ft.Column(controls, spacing=2)


def section_title(text: str) -> ft.Control:
    return ft.Text(text, size=16, weight=ft.FontWeight.W_600)


def empty_state(text: str, icon: ft.IconData = ft.Icons.INBOX) -> ft.Control:
    return ft.Container(
        padding=28,
        border_radius=12,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Column(
            [
                ft.Icon(icon, size=28, color=MUTED_COLOR),
                ft.Text(text, size=12, color=MUTED_COLOR, text_align=ft.TextAlign.CENTER),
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
        border_radius=10,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            counterparty,
                            size=14,
                            weight=ft.FontWeight.W_600,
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
                            format_signed_money(row.get("amount", 0), income_expense),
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