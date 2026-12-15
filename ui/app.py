from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import flet as ft

from ui.components.common import (
    AppState,
    DEFAULT_DB_PATH,
    PAGE_BG,
    TEXT_PRIMARY,
    WARM_GOLD,
)
from ui.pages import (
    add_record,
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
    "add": add_record.build,
}

NAV_INDEX = {key: index for index, (key, _, _) in enumerate(NAV_ITEMS)}

BACK_TITLES = {
    "bills": "账单明细",
    "stats": "统计",
    "mine": "我的",
    "ai": "AI 分析",
}

MOBILE_NAV_ITEMS = [
    ("home", "首页", ft.Icons.DASHBOARD),
    ("bills", "账单", ft.Icons.RECEIPT_LONG),
    ("add", "记一笔", ft.Icons.ADD),
    ("stats", "统计", ft.Icons.BAR_CHART),
    ("mine", "我的", ft.Icons.PERSON),
]

ICON_BOX_SIZE = 54


def _mobile_nav_item(
    key: str,
    label: str,
    icon: ft.IconData,
    selected_key: str,
    on_tap,
) -> ft.Control:
    is_add = key == "add"
    is_selected = key == selected_key

    if is_add:
        color = WARM_GOLD
        icon_control = ft.Container(
            width=ICON_BOX_SIZE,
            height=ICON_BOX_SIZE,
            border_radius=ICON_BOX_SIZE / 2,
            bgcolor=WARM_GOLD,
            alignment=ft.Alignment.CENTER,
            shadow=ft.BoxShadow(
                blur_radius=8,
                spread_radius=0,
                color=ft.Colors.with_opacity(0.25, ft.Colors.AMBER),
                offset=ft.Offset(0, 2),
            ),
            content=ft.Icon(ft.Icons.ADD, color=ft.Colors.WHITE, size=28),
        )
    else:
        color = ft.Colors.GREEN if is_selected else ft.Colors.GREY
        icon_control = ft.Container(
            width=ICON_BOX_SIZE,
            height=ICON_BOX_SIZE,
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(icon, size=24, color=color),
        )

    return ft.Container(
        expand=True,
        on_click=lambda e: on_tap(key),
        content=ft.Column(
            [
                icon_control,
                ft.Text(
                    label,
                    size=10,
                    color=color,
                    weight=(
                        ft.FontWeight.W_600
                        if (is_selected or is_add)
                        else ft.FontWeight.NORMAL
                    ),
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _mobile_nav_bar(selected_key: str, on_tap) -> ft.Control:
    return ft.Container(
        bgcolor=ft.Colors.WHITE,
        padding=ft.Padding(left=4, top=6, right=4, bottom=8),
        shadow=ft.BoxShadow(
            blur_radius=10,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
            offset=ft.Offset(0, -2),
        ),
        content=ft.Row(
            [
                _mobile_nav_item(key, label, icon, selected_key, on_tap)
                for key, label, icon in MOBILE_NAV_ITEMS
            ],
            spacing=0,
        ),
    )


def _back_bar(on_back, title: str | None = None) -> ft.Control:
    controls: list[ft.Control] = [
        ft.IconButton(
            ft.Icons.ARROW_BACK,
            icon_color=TEXT_PRIMARY,
            on_click=lambda e: on_back("home"),
        ),
    ]
    if title:
        controls.append(
            ft.Text(
                title,
                size=18,
                weight=ft.FontWeight.BOLD,
                color=TEXT_PRIMARY,
                expand=True,
                text_align=ft.TextAlign.CENTER,
            )
        )
        controls.append(ft.Container(width=48))
    return ft.Container(
        height=48,
        bgcolor=ft.Colors.WHITE,
        padding=ft.Padding(left=4, top=0, right=4, bottom=0),
        content=ft.Row(
            controls,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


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

        body_padding = 24 if is_wide else (
            0 if key in ("home", "add") else 16
        )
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
            items: list[ft.Control] = []
            if key not in ("home", "add"):
                items.append(_back_bar(navigate, BACK_TITLES.get(key)))
            items.append(body)
            if key == "home":
                items.append(_mobile_nav_bar(key, navigate))
            page.controls = [
                ft.Column(items, expand=True, spacing=0)
            ]

        page.update()

    page.on_resize = lambda e: render()
    render()


if __name__ == "__main__":
    ft.run(main)