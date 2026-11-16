from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import flet as ft

from ui.components.common import AppState, DEFAULT_DB_PATH, PAGE_BG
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
    ("home", "首页", ft.Icons.DASHBOARD),
    ("bills", "账单", ft.Icons.RECEIPT_LONG),
    ("stats", "统计", ft.Icons.BAR_CHART),
    ("mine", "我的", ft.Icons.PERSON),
]

PAGE_BUILDERS = {
    "home": dashboard.build,
    "bills": bill_list.build,
    "stats": statistics.build,
    "mine": settings.build,
    "upload": upload.build,
    "ai": ai_analysis.build,
}

NAV_INDEX = {key: index for index, (key, _, _) in enumerate(NAV_ITEMS)}


def main(page: ft.Page) -> None:
    page.title = "钱寻迹"
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.GREEN)
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = PAGE_BG
    page.padding = 0

    state = AppState(db_path=DEFAULT_DB_PATH)
    current = {"key": "home"}

    def navigate(key: str) -> None:
        current["key"] = key if key in PAGE_BUILDERS else "home"
        render()

    state.navigate = navigate

    def render() -> None:
        key = current["key"]
        width = page.width or 1200
        is_wide = width >= WIDE_BREAKPOINT

        body_padding = 24 if is_wide else (0 if key == "home" else 16)
        body = ft.Container(
            content=PAGE_BUILDERS[key](page, state),
            expand=True,
            padding=body_padding,
        )
        selected = NAV_INDEX.get(key, 0)

        if is_wide:
            rail = ft.NavigationRail(
                selected_index=selected,
                label_type=ft.NavigationRailLabelType.ALL,
                min_width=96,
                destinations=[
                    ft.NavigationRailDestination(icon=icon, label=label)
                    for _, label, icon in NAV_ITEMS
                ],
                on_change=lambda e: navigate(
                    NAV_ITEMS[e.control.selected_index][0]
                ),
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
                selected_index=selected,
                bgcolor=ft.Colors.WHITE,
                indicator_color=ft.Colors.GREEN_100,
                destinations=[
                    ft.NavigationBarDestination(icon=icon, label=label)
                    for _, label, icon in NAV_ITEMS
                ],
                on_change=lambda e: navigate(
                    NAV_ITEMS[e.control.selected_index][0]
                ),
            )
            page.controls = [
                ft.Column([body, bar], expand=True, spacing=0)
            ]

        page.update()

    page.on_resize = lambda e: render()
    render()


if __name__ == "__main__":
    ft.run(main)