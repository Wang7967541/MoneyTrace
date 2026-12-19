from __future__ import annotations

import uuid
from datetime import datetime

import flet as ft
import pandas as pd

from core.classifier.categories import (
    EXPENSE_CATEGORY_ORDER,
    INCOME_CATEGORY_ORDER,
)
from core.classifier.rule_classifier import classify_record
from database.db_manager import DBManager
from ui.components.common import (
    BRAND_START,
    BRAND_END,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    NUM_FONT,
    PRIMARY,
    TEXT_PRIMARY,
    WARM_GOLD,
    AppState,
    bill_row,
)

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DISPLAY_TIME_FORMAT = "%Y-%m-%d %H:%M"
LINE_COLOR = "#E3E8EF"
DEFAULT_EXPENSE_CATEGORY = "餐饮美食"
DEFAULT_PLATFORM = "其他"
PLATFORM_CHOICES = ("微信", "支付宝", "其他")
FIELD_HEIGHT = 40
FIELD_TOP_GAP = 14
LINE_GAP = 8


def _now_text() -> str:
    return datetime.now().strftime(TIME_FORMAT)


def _parse_time(value: str) -> str | None:
    text = (value or "").strip()
    for fmt in (TIME_FORMAT, DISPLAY_TIME_FORMAT):
        try:
            return datetime.strptime(text, fmt).strftime(TIME_FORMAT)
        except ValueError:
            continue
    return None


def _filter_amount_input(raw: str) -> str:
    """只保留数字和一个小数点。"""
    text = str(raw or "")
    cleaned = "".join(ch for ch in text if ch.isdigit() or ch == ".")
    if cleaned.count(".") > 1:
        head, _, tail = cleaned.partition(".")
        cleaned = head + "." + tail.replace(".", "")
    return cleaned


def build_manual_record(
    amount: float,
    income_expense: str,
    counterparty: str,
    remark: str,
    trade_time: str,
    category: str = "",
    platform: str = "手动",
) -> dict:
    """构造一条手动记账记录；未选分类时按备注自动推断。"""
    record = {
        "transaction_id": (
            f"manual-{datetime.now().strftime('%Y%m%d%H%M%S')}-"
            f"{uuid.uuid4().hex[:8]}"
        ),
        "trade_time": trade_time,
        "trade_type": "手动记账",
        "counterparty": counterparty.strip(),
        "counterparty_account": "",
        "goods_description": "",
        "income_expense": income_expense,
        "amount": round(float(amount), 2),
        "payment_method": "",
        "trade_status": "已记账",
        "merchant_id": "",
        "remark": remark.strip(),
        "category": category.strip(),
        "platform": platform,
    }
    if not record["category"]:
        record["category"] = classify_record(record)
    return record


def get_recent_drafts(db_path: str, limit: int = 10) -> pd.DataFrame:
    """查询最近速记草稿，最新添加的排在最前，并补齐账单行所需字段。"""
    with DBManager(db_path) as db:
        db.init_table()
        drafts = db.query_drafts(limit=limit)
    if drafts.empty:
        return drafts

    drafts = drafts.copy()
    drafts["trade_type"] = "速记草稿"
    drafts["counterparty"] = drafts["category"].fillna("").astype(str)
    drafts["goods_description"] = drafts["remark"].fillna("").astype(str)
    return drafts


def get_latest_draft(db_path: str):
    """查询最近一笔速记草稿，没有则返回 None。"""
    drafts = get_recent_drafts(db_path, limit=1)
    if drafts.empty:
        return None
    return drafts.iloc[0]


def _field_block(
    icon: ft.IconData, label: str, control: ft.Control
) -> ft.Control:
    return ft.Container(
        padding=ft.Padding(left=0, top=FIELD_TOP_GAP, right=0, bottom=0),
        content=ft.Column(
            [
                ft.Container(
                    height=FIELD_HEIGHT,
                    alignment=ft.Alignment.CENTER_LEFT,
                    content=ft.Row(
                        [
                            ft.Icon(icon, size=18, color=MUTED_COLOR),
                            ft.Text(f"{label}：", size=13, color=MUTED_COLOR),
                            control,
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
                ft.Container(height=1, bgcolor=LINE_COLOR),
            ],
            spacing=LINE_GAP,
        ),
    )


def build(page: ft.Page, state: AppState) -> ft.Control:
    selected_type = {"value": "支出"}
    selected_category = {"value": DEFAULT_EXPENSE_CATEGORY}
    selected_platform = {"value": DEFAULT_PLATFORM}
    form_state = {
        "支出": {
            "amount": "0.00",
            "category": DEFAULT_EXPENSE_CATEGORY,
            "remark": "",
            "time": _now_text(),
            "platform": DEFAULT_PLATFORM,
        },
        "收入": {
            "amount": "0.00",
            "category": "",
            "remark": "",
            "time": _now_text(),
            "platform": DEFAULT_PLATFORM,
        },
    }

    expense_text = ft.Text(
        "支出", size=22, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY
    )
    income_text = ft.Text(
        "收入", size=18, weight=ft.FontWeight.NORMAL, color=MUTED_COLOR
    )
    expense_line = ft.Container(
        width=28, height=3, border_radius=2, bgcolor=PRIMARY
    )
    income_line = ft.Container(
        width=28, height=3, border_radius=2, bgcolor=ft.Colors.TRANSPARENT
    )

    amount_field = ft.TextField(
        value="0.00",
        text_size=32,
        color=EXPENSE_COLOR,
        border=ft.NoInputBorder(),
        content_padding=ft.Padding(left=0, top=0, right=0, bottom=0),

    )
    amount_line = ft.Container(height=2, bgcolor=EXPENSE_COLOR, border_radius=1)

    category_text = ft.Text(
        DEFAULT_EXPENSE_CATEGORY,
        size=13,
        color=TEXT_PRIMARY,
        expand=True,
    )
    platform_text = ft.Text(
        DEFAULT_PLATFORM,
        size=13,
        color=TEXT_PRIMARY,
        expand=True,
    )
    time_field = ft.TextField(
        value=_now_text(),
        border=ft.NoInputBorder(),
        content_padding=ft.Padding(left=0, top=0, right=0, bottom=0),
        text_size=13,
        color=TEXT_PRIMARY,
        expand=True,
        height=40,
    )
    remark_field = ft.TextField(
        hint_text="添加备注",
        border=ft.NoInputBorder(),
        content_padding=ft.Padding(left=0, top=0, right=0, bottom=0),
        text_size=13,
        color=TEXT_PRIMARY,
        expand=True,
        height=FIELD_HEIGHT,
    )
    result_text = ft.Text("", size=12)
    save_button = ft.FilledButton(
        "保存",
        icon=ft.Icons.CHECK,
        height=48,
        width=200,
        style=ft.ButtonStyle(bgcolor=PRIMARY, color=ft.Colors.WHITE),
    )

    recent_list = ft.Column(spacing=8)
    ACTION_WIDTH = 144
    ROW_HEIGHT = 60

    def remove_draft(draft: pd.Series) -> None:
        try:
            with DBManager(state.db_path) as db:
                db.init_table()
                db.delete_draft(str(draft.get("transaction_id") or ""))
        except Exception as exc:
            result_text.value = f"删除失败：{exc}"
            result_text.color = EXPENSE_COLOR
        else:
            result_text.value = "已删除草稿"
            result_text.color = MUTED_COLOR
            refresh_recent()
        page.update()

    def do_import_draft(draft: pd.Series) -> None:
        record = {
            "transaction_id": str(draft.get("transaction_id") or ""),
            "trade_time": str(draft.get("trade_time") or ""),
            "trade_type": "速记草稿",
            "counterparty": str(draft.get("category") or ""),
            "counterparty_account": "",
            "goods_description": "",
            "income_expense": str(draft.get("income_expense") or ""),
            "amount": float(draft.get("amount") or 0),
            "payment_method": "",
            "trade_status": "已记账",
            "merchant_id": "",
            "remark": str(draft.get("remark") or ""),
            "category": str(draft.get("category") or ""),
            "platform": str(draft.get("platform") or "其他"),
        }
        page.pop_dialog()
        try:
            with DBManager(state.db_path) as db:
                db.init_table()
                stats = db.insert_bills(pd.DataFrame([record]))
                if stats["inserted"]:
                    db.delete_draft(record["transaction_id"])
        except Exception as exc:
            result_text.value = f"导入失败：{exc}"
            result_text.color = EXPENSE_COLOR
        else:
            if stats["inserted"]:
                result_text.value = "已导入正式账单"
                result_text.color = INCOME_COLOR
                refresh_recent()
            else:
                result_text.value = "该草稿已存在于正式账单"
                result_text.color = MUTED_COLOR
        page.update()

    def ask_import_draft(draft: pd.Series) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("是否导入正式账单？"),
                content=ft.Text(
                    "导入后该草稿将转为正式账单，参与统计和资产计算，"
                    "并从草稿中移除。",
                    size=13,
                ),
                actions=[
                    ft.TextButton(
                        "否",
                        on_click=lambda e: (page.pop_dialog(), page.update()),
                    ),
                    ft.FilledButton(
                        "是",
                        on_click=lambda e: do_import_draft(draft),
                        style=ft.ButtonStyle(
                            bgcolor=PRIMARY, color=ft.Colors.WHITE
                        ),
                    ),
                ],
            )
        )

    def draft_swipe_row(draft: pd.Series) -> ft.Control:
        avail = max(260, (page.width or 400) - 40)

        card = ft.Container(width=avail, content=bill_row(draft))
        add_btn = ft.Container(
            width=ACTION_WIDTH / 2,
            height=ROW_HEIGHT,
            bgcolor="#1E90FF",
            alignment=ft.Alignment.CENTER,
            on_click=lambda e: ask_import_draft(draft),
            content=ft.Text("添加", size=12, color=ft.Colors.WHITE),
        )
        del_btn = ft.Container(
            width=ACTION_WIDTH / 2,
            height=ROW_HEIGHT,
            bgcolor="#E74C3C",
            alignment=ft.Alignment.CENTER,
            on_click=lambda e: remove_draft(draft),
            content=ft.Text("删除", size=12, color=ft.Colors.WHITE),
        )
        scroller = ft.Row(
            [card, add_btn, del_btn],
            spacing=0,
            height=ROW_HEIGHT,
            scroll=ft.ScrollMode.HIDDEN,
        )
        return ft.Container(
            width=avail,
            height=ROW_HEIGHT,
            content=scroller,
        )

    def refresh_recent() -> None:
        try:
            drafts = get_recent_drafts(state.db_path, limit=10)
        except Exception:
            drafts = None

        if drafts is None or drafts.empty:
            recent_list.controls = [
                ft.Text("暂无速记草稿", size=12, color=MUTED_COLOR)
            ]
            return

        recent_list.controls = [
            draft_swipe_row(row) for _, row in drafts.iterrows()
        ]

    recent_card = ft.Column(
        [
            ft.Text("最近记的草稿（左滑展开）", size=12, color=MUTED_COLOR),
            recent_list,
            ft.Text(
                "速记草稿不进入正式账单，不影响统计与资产。",
                size=12,
                color=MUTED_COLOR,
            ),
        ],
        spacing=10,
    )

    refresh_recent()

    def clear_amount(e=None) -> None:
        amount_field.value = ""
        form_state[selected_type["value"]]["amount"] = ""
        page.update()

    def filter_amount(e=None) -> None:
        current = amount_field.value or ""
        cleaned = _filter_amount_input(current)
        if cleaned != current:
            amount_field.value = cleaned
        form_state[selected_type["value"]]["amount"] = (
            amount_field.value or ""
        )
        page.update()

    amount_field.on_focus = clear_amount
    amount_field.on_change = filter_amount

    def photo_tip(e=None) -> None:
        result_text.value = "照片识别功能即将上线"
        result_text.color = MUTED_COLOR
        page.update()

    def open_category_dialog(e=None) -> None:
        categories = (
            EXPENSE_CATEGORY_ORDER
            if selected_type["value"] == "支出"
            else INCOME_CATEGORY_ORDER
        )

        def pick(category: str) -> None:
            selected_category["value"] = category
            category_text.value = category
            category_text.color = TEXT_PRIMARY
            page.pop_dialog()
            page.update()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("选择分类"),
                content=ft.Container(
                    width=280,
                    height=320,
                    content=ft.Column(
                        [
                            ft.Container(
                                on_click=lambda e, c=category: pick(c),
                                padding=ft.Padding(
                                    left=8, top=10, right=8, bottom=10
                                ),
                                content=ft.Text(
                                    category, size=14, color=TEXT_PRIMARY
                                ),
                            )
                            for category in categories
                        ],
                        spacing=0,
                        scroll=ft.ScrollMode.AUTO,
                    ),
                ),
            )
        )

    def open_platform_dialog(e=None) -> None:
        def pick(platform: str) -> None:
            selected_platform["value"] = platform
            platform_text.value = platform
            platform_text.color = TEXT_PRIMARY
            page.pop_dialog()
            page.update()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("选择平台"),
                content=ft.Container(
                    width=280,
                    content=ft.Column(
                        [
                            ft.Container(
                                on_click=lambda e, p=platform: pick(p),
                                padding=ft.Padding(
                                    left=8, top=10, right=8, bottom=10
                                ),
                                content=ft.Text(
                                    platform, size=14, color=TEXT_PRIMARY
                                ),
                            )
                            for platform in PLATFORM_CHOICES
                        ],
                        spacing=0,
                    ),
                ),
            )
        )

    def refresh_type_styles() -> None:
        is_expense = selected_type["value"] == "支出"

        expense_text.size = 22 if is_expense else 18
        expense_text.weight = (
            ft.FontWeight.BOLD if is_expense else ft.FontWeight.NORMAL
        )
        expense_text.color = TEXT_PRIMARY if is_expense else MUTED_COLOR
        expense_line.bgcolor = (
            PRIMARY if is_expense else ft.Colors.TRANSPARENT
        )

        income_text.size = 18 if is_expense else 22
        income_text.weight = (
            ft.FontWeight.NORMAL if is_expense else ft.FontWeight.BOLD
        )
        income_text.color = MUTED_COLOR if is_expense else TEXT_PRIMARY
        income_line.bgcolor = (
            ft.Colors.TRANSPARENT if is_expense else PRIMARY
        )

        amount_color = EXPENSE_COLOR if is_expense else INCOME_COLOR
        amount_field.color = amount_color
        amount_line.bgcolor = amount_color


        page.update()

    def store_current_form() -> None:
        form_state[selected_type["value"]] = {
            "amount": amount_field.value or "",
            "category": selected_category["value"],
            "remark": remark_field.value or "",
            "time": time_field.value or "",
            "platform": selected_platform["value"],
        }

    def load_form(value: str) -> None:
        data = form_state[value]
        amount_field.value = data["amount"] or "0.00"
        selected_category["value"] = data["category"]
        category_text.value = data["category"] or "选择分类"
        category_text.color = (
            TEXT_PRIMARY if data["category"] else MUTED_COLOR
        )
        remark_field.value = data["remark"]
        time_field.value = data["time"] or _now_text()
        selected_platform["value"] = data["platform"]
        platform_text.value = data["platform"] or DEFAULT_PLATFORM

    def choose_type(value: str) -> None:
        if value == selected_type["value"]:
            return
        store_current_form()
        selected_type["value"] = value
        refresh_type_styles()
        load_form(value)
        page.update()

    def go_home(e=None) -> None:
        if state.navigate is not None:
            state.navigate("home")

    def reset_form() -> None:
        current_type = selected_type["value"]
        default_category = (
            DEFAULT_EXPENSE_CATEGORY if current_type == "支出" else ""
        )
        form_state[current_type] = {
            "amount": "0.00",
            "category": default_category,
            "remark": "",
            "time": _now_text(),
            "platform": DEFAULT_PLATFORM,
        }
        amount_field.value = "0.00"
        remark_field.value = ""
        time_field.value = _now_text()
        selected_category["value"] = default_category
        category_text.value = default_category or "选择分类"
        category_text.color = (
            TEXT_PRIMARY if default_category else MUTED_COLOR
        )
        selected_platform["value"] = DEFAULT_PLATFORM
        platform_text.value = DEFAULT_PLATFORM

    def persist(record: dict, to_bills: bool) -> None:
        page.pop_dialog()
        try:
            with DBManager(state.db_path) as db:
                db.init_table()
                if to_bills:
                    stats = db.insert_bills(pd.DataFrame([record]))
                else:
                    stats = db.insert_drafts(pd.DataFrame([record]))
        except Exception as exc:
            result_text.value = f"保存失败：{exc}"
            result_text.color = EXPENSE_COLOR
            page.update()
            return

        if stats["inserted"]:
            result_text.value = (
                "已导入正式账单" if to_bills else "已保存速记草稿"
            )
            result_text.color = INCOME_COLOR
            reset_form()
            refresh_recent()
        else:
            result_text.value = "保存失败：记录重复或无效"
            result_text.color = EXPENSE_COLOR

        page.update()

    def save(e=None) -> None:
        try:
            amount = float((amount_field.value or "").strip())
        except ValueError:
            result_text.value = "请输入有效金额"
            result_text.color = EXPENSE_COLOR
            page.update()
            return

        if amount <= 0:
            result_text.value = "金额必须大于 0"
            result_text.color = EXPENSE_COLOR
            page.update()
            return

        trade_time = _parse_time(time_field.value or "")
        if trade_time is None:
            result_text.value = "时间格式应为 YYYY-MM-DD HH:MM:SS"
            result_text.color = EXPENSE_COLOR
            page.update()
            return

        record = build_manual_record(
            amount=amount,
            income_expense=selected_type["value"],
            counterparty="",
            remark=remark_field.value or "",
            trade_time=trade_time,
            category=selected_category["value"],
            platform=selected_platform["value"],
        )

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("是否导入正式账单？"),
                content=ft.Text(
                    "选择「是」导入正式账单，参与统计和资产计算；"
                    "选择「否」仅保存为速记草稿。",
                    size=13,
                ),
                actions=[
                    ft.TextButton(
                        "否",
                        on_click=lambda e: persist(record, False),
                    ),
                    ft.FilledButton(
                        "是",
                        on_click=lambda e: persist(record, True),
                        style=ft.ButtonStyle(
                            bgcolor=PRIMARY,
                            color=ft.Colors.WHITE,
                        ),
                    ),
],
            )
        )

    save_button.on_click = save

    type_row = ft.Row(
        [
            ft.Container(
                on_click=lambda e: choose_type("支出"),
                content=ft.Column(
                    [expense_text, expense_line],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
            ft.Container(
                on_click=lambda e: choose_type("收入"),
                content=ft.Column(
                    [income_text, income_line],
                    spacing=4,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ),
        ],
        spacing=32,
    )

    amount_block = ft.Column(
        [
            ft.Row(
                [
                    ft.Container(amount_field, expand=True),
                    ft.IconButton(
                        ft.Icons.PHOTO_CAMERA,
                        icon_color=MUTED_COLOR,
                        on_click=photo_tip,
                    ),
                ],
                spacing=4,
            ),
            amount_line,
        ],
        spacing=0,
    )

    category_block = ft.Container(
        padding=ft.Padding(left=0, top=FIELD_TOP_GAP, right=0, bottom=0),
        on_click=open_category_dialog,
        content=ft.Column(
            [
                ft.Container(
                    height=FIELD_HEIGHT,
                    alignment=ft.Alignment.CENTER_LEFT,
                    content=ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.CATEGORY,
                                size=18,
                                color=MUTED_COLOR,
                            ),
                            ft.Text("分类：", size=13, color=MUTED_COLOR),
                            category_text,
                            ft.Icon(
                                ft.Icons.KEYBOARD_ARROW_DOWN,
                                size=18,
                                color=MUTED_COLOR,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
                ft.Container(height=1, bgcolor=LINE_COLOR),
            ],
            spacing=LINE_GAP,
        ),
    )

    platform_block = ft.Container(
        padding=ft.Padding(left=0, top=FIELD_TOP_GAP, right=0, bottom=0),
        on_click=open_platform_dialog,
        content=ft.Column(
            [
                ft.Container(
                    height=FIELD_HEIGHT,
                    alignment=ft.Alignment.CENTER_LEFT,
                    content=ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.ACCOUNT_BALANCE_WALLET,
                                size=18,
                                color=MUTED_COLOR,
                            ),
                            ft.Text("平台：", size=13, color=MUTED_COLOR),
                            platform_text,
                            ft.Icon(
                                ft.Icons.KEYBOARD_ARROW_DOWN,
                                size=18,
                                color=MUTED_COLOR,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ),
                ft.Container(height=1, bgcolor=LINE_COLOR),
            ],
            spacing=LINE_GAP,
        ),
    )

    time_block = _field_block(ft.Icons.SCHEDULE, "时间", time_field)
    remark_block = _field_block(ft.Icons.EDIT_NOTE, "备注", remark_field)

    return ft.Column(
        [
            ft.Container(
                height=56,
                bgcolor=ft.Colors.WHITE,
                padding=ft.Padding(left=4, top=0, right=4, bottom=0),
                content=ft.Row(
                    [
                        ft.IconButton(
                            ft.Icons.ARROW_BACK,
                            icon_color=TEXT_PRIMARY,
                            on_click=go_home,
                        ),
                        ft.Text(
                            "记一笔",
                            size=18,
                            weight=ft.FontWeight.BOLD,
                            color=TEXT_PRIMARY,
                            expand=True,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Container(width=48),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
            ),
            ft.Container(
                padding=ft.Padding(left=20, top=8, right=20, bottom=24),
                content=ft.Column(
                    [
                        type_row,
                        ft.Container(
                            padding=ft.Padding(top=18),
                            content=amount_block,
                        ),
                        category_block,
                        platform_block,
                        time_block,
                        remark_block,
                        ft.Container(
                            padding=ft.Padding(top=16),
                            content=recent_card,
                        ),
                        ft.Container(
                            padding=ft.Padding(top=20),
                            content=ft.Row(
                                [save_button],
                                alignment=ft.MainAxisAlignment.CENTER,
                            ),
                        ),
                        ft.Container(
                            padding=ft.Padding(top=8),
                            content=result_text,
                        ),
                    ],
                    spacing=0,
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=0,
    )