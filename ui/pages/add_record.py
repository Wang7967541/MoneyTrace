from __future__ import annotations

import uuid
from datetime import datetime

import flet as ft
import pandas as pd

from core.classifier.rule_classifier import classify_record
from database.db_manager import DBManager
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    TEXT_PRIMARY,
    WARM_GOLD,
    AppState,
)

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DISPLAY_TIME_FORMAT = "%Y-%m-%d %H:%M"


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


def build_manual_record(
    amount: float,
    income_expense: str,
    counterparty: str,
    remark: str,
    trade_time: str,
) -> dict:
    """构造一条手动记账记录，分类按对方/备注自动推断。"""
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
        "category": "",
        "platform": "手动",
    }
    record["category"] = classify_record(record)
    return record


def build(page: ft.Page, state: AppState) -> ft.Control:
    amount_field = ft.TextField(
        label="金额（元）",
        hint_text="0.00",
        autofocus=True,
    )
    income_dropdown = ft.Dropdown(
        label="收支类型",
        value="支出",
        options=[
            ft.DropdownOption(key="支出", text="支出"),
            ft.DropdownOption(key="收入", text="收入"),
        ],
        dense=True,
    )
    counterparty_field = ft.TextField(
        label="交易对方",
        hint_text="例如：美团、超市（选填）",
    )
    remark_field = ft.TextField(
        label="备注",
        hint_text="选填",
    )
    time_field = ft.TextField(
        label="交易时间",
        value=_now_text(),
        hint_text="YYYY-MM-DD HH:MM:SS",
    )
    result_text = ft.Text("", size=12)
    save_button = ft.FilledButton(
        "保存",
        icon=ft.Icons.CHECK,
        height=48,
        style=ft.ButtonStyle(
            bgcolor=WARM_GOLD,
            color=ft.Colors.WHITE,
        ),
    )

    def go_home(e=None) -> None:
        if state.navigate is not None:
            state.navigate("home")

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
            result_text.value = "交易时间格式应为 YYYY-MM-DD HH:MM:SS"
            result_text.color = EXPENSE_COLOR
            page.update()
            return

        record = build_manual_record(
            amount=amount,
            income_expense=income_dropdown.value or "支出",
            counterparty=counterparty_field.value or "",
            remark=remark_field.value or "",
            trade_time=trade_time,
        )

        try:
            with DBManager(state.db_path) as db:
                db.init_table()
                stats = db.insert_bills(pd.DataFrame([record]))
        except Exception as exc:
            result_text.value = f"保存失败：{exc}"
            result_text.color = EXPENSE_COLOR
        else:
            if stats["inserted"]:
                result_text.value = "已记一笔"
                result_text.color = INCOME_COLOR
                amount_field.value = ""
                counterparty_field.value = ""
                remark_field.value = ""
                time_field.value = _now_text()
            else:
                result_text.value = "保存失败：记录重复或无效"
                result_text.color = EXPENSE_COLOR

        page.update()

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
                padding=16,
                content=ft.Container(
                    padding=16,
                    border_radius=16,
                    bgcolor=ft.Colors.WHITE,
                    content=ft.Column(
                        [
                            amount_field,
                            income_dropdown,
                            counterparty_field,
                            remark_field,
                            time_field,
                            save_button,
                            result_text,
                        ],
                        spacing=12,
                    ),
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=0,
    )