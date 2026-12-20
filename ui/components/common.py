from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft
import pandas as pd

from database.db_manager import DBManager, DEFAULT_DB_PATH

PAGE_BG = "#F4F7FB"
TEXT_PRIMARY = "#1E2A3B"
TEXT_SECONDARY = "#64748B"
BRAND_START = "#2DD4BF"
BRAND_END = "#3B82F6"
WARM_GOLD = "#E8A33D"
WARM_GOLD_LIGHT = "#F7C873"
CARD_BG = ft.Colors.WHITE

# ---- 设计系统 tokens（取自 assets/icon.png：蓝主 / 青绿辅 / 暖金点缀 / 紫辅）----
BLUE = "#3B82F6"
BLUE_WEAK = "#EAF1FE"
TEAL = "#14B8A6"
TEAL_WEAK = "#E3F6F3"
GOLD = "#E8A33D"
GOLD_WEAK = "#FDF1DC"
PURPLE = "#6C63FF"
PURPLE_WEAK = "#EEEBFE"

PRIMARY = BLUE               # 主交互色（蓝）
PRIMARY_HOVER = "#2563EB"
PRIMARY_WEAK = BLUE_WEAK
CARD_DARK = "#1E2235"        # 财务卡深海军蓝（呼应图标底色）
ACCENT_GOLD = "#F5B041"      # 暖金点缀（呼应图标金币）
SURFACE = ft.Colors.WHITE
SURFACE_MUTED = "#EEF1F6"
BORDER = "#E3E8EF"
DIVIDER = "#EEF1F6"

INCOME_COLOR = "#16A34A"     # 收入绿
EXPENSE_COLOR = "#DC2626"    # 支出红
MUTED_COLOR = TEXT_SECONDARY
ACCENT_COLOR = PRIMARY

# ---- 一致性 tokens（圆角 / 阴影 / 字号字阶）----
RADIUS_CARD = 12
RADIUS_BUTTON = 10
RADIUS_INPUT = 8
SHADOW_SOFT = ft.BoxShadow(
    blur_radius=10,
    spread_radius=0,
    color=ft.Colors.with_opacity(0.06, "#0F172A"),
    offset=ft.Offset(0, 2),
)
FS_MICRO = 11
FS_CAPTION = 12
FS_BODY = 14
FS_TITLE = 16
FS_H2 = 18
FS_H1 = 20
FS_DISPLAY = 28
NUM_FONT = "Consolas"  # 金额等宽数字字体（tabular，右对齐不抖动）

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


def show_snack(page, message: str, kind: str = "info") -> None:
    """非阻塞提示：成功/失败/信息，3 秒自动消失。"""
    styles = {
        "success": (INCOME_COLOR, ft.Icons.CHECK_CIRCLE_OUTLINE),
        "error": (EXPENSE_COLOR, ft.Icons.ERROR_OUTLINE),
        "info": ("#1E2A3B", ft.Icons.INFO_OUTLINE),
    }
    bgcolor, icon = styles.get(kind, styles["info"])
    page.show_dialog(
        ft.SnackBar(
            content=ft.Row(
                [
                    ft.Icon(icon, size=18, color="#FFFFFF"),
                    ft.Text(message, size=13, color="#FFFFFF", expand=True),
                ],
                spacing=8,
            ),
            bgcolor=bgcolor,
            duration=3000,
        )
    )


def confirm_dialog(
    page,
    title: str,
    message: str = "",
    confirm_text: str = "确定",
    cancel_text: str = "取消",
    on_confirm=None,
    on_cancel=None,
    danger: bool = False,
) -> None:
    """统一确认弹窗：破坏性操作（danger）用红色确认。"""

    def _close() -> None:
        page.pop_dialog()
        page.update()

    def _confirm(ev=None) -> None:
        _close()
        if on_confirm is not None:
            on_confirm()

    def _cancel(ev=None) -> None:
        _close()
        if on_cancel is not None:
            on_cancel()

    page.show_dialog(
        ft.AlertDialog(
            title=ft.Text(
                title,
                size=16,
                weight=ft.FontWeight.W_600,
                color=TEXT_PRIMARY,
            ),
            content=(
                ft.Text(message, size=13, color=TEXT_SECONDARY)
                if message
                else None
            ),
            actions=[
                ft.TextButton(cancel_text, on_click=_cancel),
                ft.FilledButton(
                    confirm_text,
                    on_click=_confirm,
                    style=ft.ButtonStyle(
                        bgcolor=EXPENSE_COLOR if danger else PRIMARY,
                        color="#FFFFFF",
                    ),
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
    )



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
    """浅色渐变财务摘要卡（浅蓝→浅青→浅紫，鲜明清爽，深色文字保证可读）。"""
    return ft.Container(
        border_radius=12,
        padding=20,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#E8F1FE", "#E3F6F3", "#EDE9FE"],
        ),

        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("总资产", size=12, color=PRIMARY),
                        ft.Container(expand=True),
                        ft.IconButton(
                            ft.Icons.EDIT,
                            icon_size=16,
                            icon_color=PRIMARY,
                            on_click=on_edit,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Text(
                    format_money(total_assets),
                    size=28,
                    weight=ft.FontWeight.BOLD,
                    color=TEXT_PRIMARY,
                    font_family=NUM_FONT,
                ),
                ft.Container(height=1, bgcolor=BORDER),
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
                    size=12,
                    color=TEXT_SECONDARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    format_money(value),
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_PRIMARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                    font_family=NUM_FONT,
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
                    size=12,
                    color=TEXT_SECONDARY,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    display,
                    size=11,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_PRIMARY,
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
        border_radius=12,
        padding=20,
        on_click=on_click,
        shadow=SHADOW_SOFT,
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
        border_radius=RADIUS_CARD,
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
        ft.Text(
            value,
            size=20,
            weight=ft.FontWeight.BOLD,
            color=color,
            font_family=NUM_FONT,
        ),
    ]
    if subtitle:
        details.append(ft.Text(subtitle, size=11, color=MUTED_COLOR))

    return ft.Container(
        col={"xs": 6, "md": 3},
        content=ft.Container(
            padding=14,
            border_radius=RADIUS_CARD,
            bgcolor=SURFACE,
            shadow=SHADOW_SOFT,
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
        border_radius=RADIUS_CARD,
        bgcolor=ft.Colors.WHITE,
        shadow=SHADOW_SOFT,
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
                            font_family=NUM_FONT,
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