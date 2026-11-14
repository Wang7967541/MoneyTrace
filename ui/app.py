from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import flet as ft

from ui.components.common import AppState, DEFAULT_DB_PATH
from ui.pages import (
    ai_analysis,
    bill_list,
    dashboard,
    settings,
    statistics,
    upload,
)

WIDE_BREAKPOINT = 900

NAV_ITEMS = [
    ("概览", ft.Icons.DASHBOARD, dashboard.build),
    ("明细", ft.Icons.RECEIPT_LONG, bill_list.build),
    ("统计", ft.Icons.BAR_CHART, statistics.build),
    ("上传", ft.Icons.UPLOAD_FILE, upload.build),
    ("AI", ft.Icons.SMART_TOY, ai_analysis.build),
    ("设置", ft.Icons.SETTINGS, settings.build),
]


def main(page: ft.Page) -> None:
    page.title = "钱循迹"
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.GREEN)
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.padding = 0

    state = AppState(db_path=DEFAULT_DB_PATH)
    current = {"index": 0}

    def navigate(index: int) -> None:
        current["index"] = index
        render()

    def render() -> None:
        index = current["index"]
        width = page.width or 1200
        is_wide = width >= WIDE_BREAKPOINT

        body = ft.Container(
            content=NAV_ITEMS[index][2](page, state),
            expand=True,
            padding=24 if is_wide else 14,
        )

        if is_wide:
            rail = ft.NavigationRail(
                selected_index=index,
                label_type=ft.NavigationRailLabelType.ALL,
                min_width=96,
                destinations=[
                    ft.NavigationRailDestination(icon=icon, label=label)
                    for label, icon, _ in NAV_ITEMS
                ],
                on_change=lambda e: navigate(e.control.selected_index),
            )
            page.controls = [
                ft.Row(
                    [rail, ft.VerticalDivider(width=1), body],
                    expand=True,
                    spacing=0,
                )
            ]
        else:
            bar = ft.NavigationBar(
                selected_index=index,
                label_behavior=ft.NavigationBarLabelBehavior.ONLY_SHOW_SELECTED,
                destinations=[
                    ft.NavigationBarDestination(icon=icon, label=label)
                    for label, icon, _ in NAV_ITEMS
                ],
                on_change=lambda e: navigate(e.control.selected_index),
            )
            page.controls = [
                ft.Column([body, bar], expand=True, spacing=0)
            ]

        page.update()

    page.on_resize = lambda e: render()
    render()


if __name__ == "__main__":
    ft.run(main)