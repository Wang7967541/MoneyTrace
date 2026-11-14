from __future__ import annotations

import flet as ft
import pandas as pd

from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    empty_state,
    format_money,
)


def monthly_bar_chart(monthly: pd.DataFrame, max_bar_height: int = 120) -> ft.Control:
    if monthly is None or monthly.empty:
        return empty_state("暂无月度数据", icon=ft.Icons.BAR_CHART)

    income_values = pd.to_numeric(monthly["income"], errors="coerce").fillna(0.0)
    expense_values = pd.to_numeric(monthly["expense"], errors="coerce").fillna(0.0)
    max_amount = max(float(income_values.max()), float(expense_values.max()), 1.0)

    groups: list[ft.Control] = []
    for month, income, expense in zip(
        monthly["month"], income_values, expense_values
    ):
        income_height = max(2.0, float(income) / max_amount * max_bar_height)
        expense_height = max(2.0, float(expense) / max_amount * max_bar_height)

        bars = ft.Row(
            [
                ft.Container(
                    width=16,
                    height=income_height,
                    bgcolor=INCOME_COLOR,
                    border_radius=4,
                    tooltip=f"收入 {format_money(income)}",
                ),
                ft.Container(
                    width=16,
                    height=expense_height,
                    bgcolor=EXPENSE_COLOR,
                    border_radius=4,
                    tooltip=f"支出 {format_money(expense)}",
                ),
            ],
            spacing=4,
            alignment=ft.MainAxisAlignment.CENTER,
        )

        groups.append(
            ft.Column(
                [
                    ft.Container(
                        height=max_bar_height,
                        content=ft.Column(
                            [bars],
                            alignment=ft.MainAxisAlignment.END,
                            expand=True,
                        ),
                    ),
                    ft.Text(str(month), size=10, color=MUTED_COLOR),
                ],
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    legend = ft.Row(
        [
            _legend_item(INCOME_COLOR, "收入"),
            _legend_item(EXPENSE_COLOR, "支出"),
        ],
        spacing=16,
    )

    return ft.Column(
        [
            legend,
            ft.Row(groups, spacing=18, scroll=ft.ScrollMode.AUTO),
        ],
        spacing=10,
    )


def _legend_item(color, label: str) -> ft.Control:
    return ft.Row(
        [
            ft.Container(width=10, height=10, bgcolor=color, border_radius=2),
            ft.Text(label, size=11, color=MUTED_COLOR),
        ],
        spacing=4,
    )