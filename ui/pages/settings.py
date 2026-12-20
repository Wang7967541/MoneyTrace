from __future__ import annotations

import asyncio

from datetime import datetime
from pathlib import Path

import flet as ft

from service.stats_service import platform_summary, summarize
from ui.components.common import (
    DIVIDER,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    NUM_FONT,
    PRIMARY,
    RADIUS_CARD,
    SHADOW_SOFT,
    SURFACE,
    TEXT_PRIMARY,
    AppState,
    format_money,
    load_bills,
    page_title,
    section_title,
    show_snack,
)
from utils.exporter import DEFAULT_BACKUP_DIR, backup_database



def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def _span_days(start, end) -> int:
    try:
        s = datetime.strptime(str(start)[:10], "%Y-%m-%d")
        e = datetime.strptime(str(end)[:10], "%Y-%m-%d")
        return max(1, (e - s).days + 1)
    except (ValueError, TypeError):
        return 0


def _stat(label: str, value: str) -> ft.Control:
    return ft.Column(
        [
            ft.Text(
                value,
                size=18,
                weight=ft.FontWeight.W_600,
                color=TEXT_PRIMARY,
                font_family=NUM_FONT,
            ),
            ft.Text(label, size=11, color=MUTED_COLOR),
        ],
        spacing=2,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _row(
    icon: ft.IconData,
    title: str,
    value: str = "",
    on_click=None,
    show_arrow: bool = False,
) -> ft.Control:
    cells: list[ft.Control] = [
        ft.Icon(icon, size=18, color=PRIMARY),
        ft.Text(title, size=14, color=TEXT_PRIMARY, expand=True),
    ]
    if value:
        cells.append(ft.Text(value, size=12, color=MUTED_COLOR))
    if show_arrow:
        cells.append(
            ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=MUTED_COLOR)
        )
    return ft.Container(
        on_click=on_click,
        padding=ft.Padding(left=14, top=13, right=14, bottom=13),
        content=ft.Row(
            cells,
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _group(rows: list[ft.Control]) -> ft.Control:
    children: list[ft.Control] = []
    for index, row in enumerate(rows):
        if index > 0:
            children.append(
                ft.Container(
                    height=1,
                    bgcolor=DIVIDER,
                    margin=ft.Margin(left=14, top=0, right=14, bottom=0),
                )
            )
        children.append(row)
    return ft.Container(
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Column(children, spacing=0),
    )


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)
    summary = summarize(bills)
    platforms = platform_summary(bills)

    db_file = Path(state.db_path)
    size_kb = db_file.stat().st_size / 1024 if db_file.exists() else 0.0
    days = _span_days(summary["start"], summary["end"])

    platform_controls = (
        [
            ft.Row(
                [
                    ft.Text(
                        str(row["platform"]),
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Text(
                        f'{int(row["count"])} 笔 · 收入 {format_money(row["income"])}'
                        f' · 支出 {format_money(row["expense"])}',
                        size=12,
                        color=MUTED_COLOR,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            )
            for _, row in platforms.iterrows()
        ]
        if not platforms.empty
        else [ft.Text("暂无数据", size=12, color=MUTED_COLOR)]
    )

    backups = (
        sorted(
            DEFAULT_BACKUP_DIR.glob("money_tracker_*.db"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        if DEFAULT_BACKUP_DIR.exists()
        else []
    )
    if backups:
        latest = backups[0]
        backup_hint = (
            f"最近备份：{latest.name}"
            f"（{latest.stat().st_size / 1024:,.1f} KB，共 {len(backups)} 份）"
        )
    else:
        backup_hint = "尚未创建备份"

    backup_text = ft.Text("", size=12)

    async def run_backup(e=None) -> None:
        backup_button.disabled = True
        backup_text.value = "正在备份…"
        backup_text.color = MUTED_COLOR
        page.update()
        try:
            target = await asyncio.to_thread(backup_database, state.db_path)
        except Exception as exc:  # noqa: BLE001
            show_snack(page, f"备份失败：{exc}", "error")
            backup_text.value = ""
        else:
            show_snack(page, "备份完成", "success")
            backup_text.value = f"已备份到：{target}"
            backup_text.color = MUTED_COLOR
        finally:
            backup_button.disabled = False
            page.update()

    backup_button = ft.FilledButton(
        "立即备份",
        icon=ft.Icons.STORAGE,
        on_click=run_backup,
        height=44,
        style=ft.ButtonStyle(bgcolor=PRIMARY, color="#FFFFFF"),
    )

    # ---- 顶部概况卡（本地记账档案）----
    profile_card = ft.Container(
        border_radius=RADIUS_CARD,
        padding=18,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#E8F1FE", "#E3F6F3", "#EDE9FE"],
        ),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            width=48,
                            height=48,
                            border_radius=24,
                            bgcolor=SURFACE,
                            alignment=ft.Alignment.CENTER,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                            content=ft.Image(
                                src="icon_small.png",
                                width=48,
                                height=48,
                                fit=ft.BoxFit.COVER,
                            ),
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    "钱寻迹",
                                    size=18,
                                    weight=ft.FontWeight.W_600,
                                    color=TEXT_PRIMARY,
                                ),
                                ft.Text(
                                    "本地记账 · 数据只留在你手中",
                                    size=12,
                                    color=MUTED_COLOR,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(
                    height=1, bgcolor=ft.Colors.with_opacity(0.5, "#FFFFFF")
                ),
                ft.Row(
                    [
                        _stat("记账笔数", str(summary["count"])),
                        _stat("记账天数", str(days) if days else "—"),
                        _stat("数据大小", f"{size_kb:,.0f} KB"),
                    ],
                ),
            ],
            spacing=14,
        ),
    )

    # ---- 数据管理 ----
    data_rows = [
        _row(
            ft.Icons.RECEIPT_LONG, "记录总数", f'{summary["count"]} 笔'
        ),
        _row(
            ft.Icons.DATE_RANGE,
            "时间范围",
            f'{summary["start"] or "—"} ~ {summary["end"] or "—"}',
        ),
        _row(ft.Icons.STORAGE, "文件大小", f"{size_kb:,.1f} KB"),
        ft.Container(
            padding=ft.Padding(left=14, top=6, right=14, bottom=12),
            content=ft.Text(
                f"数据库位置：{db_file.resolve()}",
                size=10,
                color=MUTED_COLOR,
                selectable=True,
            ),
        ),
    ]

    # ---- 数据备份 ----
    backup_card = ft.Container(
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        padding=16,
        content=ft.Column(
            [
                ft.Text(backup_hint, size=13, color=TEXT_PRIMARY),
                backup_button,
                backup_text,
                ft.Text(
                    "备份保存在 data/backups/，最多保留最近 10 份；"
                    "该目录已加入 .gitignore。",
                    size=11,
                    color=MUTED_COLOR,
                ),
            ],
            spacing=12,
        ),
    )

    # ---- 平台分布 ----
    platform_card = ft.Container(
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        padding=16,
        content=ft.Column(platform_controls, spacing=12),
    )

    # ---- 隐私与安全 ----
    about_card = ft.Container(
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        padding=16,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.SHIELD_OUTLINED, size=18, color=PRIMARY),
                        ft.Text(
                            "数据只存在本机",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_PRIMARY,
                        ),
                    ],
                    spacing=8,
                ),
                ft.Text(
                    "所有账单数据只保存在本机 SQLite 文件中，应用不会自动上传。\n"
                    "AI 分析仅在点击后调用，默认只发送聚合统计与商户/商品名称，"
                    "不含单号、备注、账号与精确时间；可在 .env 关闭商户名称。\n"
                    "数据库、备份、导出与 .env 均已加入 .gitignore，避免误提交。",
                    size=12,
                    color=MUTED_COLOR,
                ),
                ft.Container(
                    height=1, bgcolor=DIVIDER
                ),
                ft.Text(
                    "钱寻迹 · 本地优先的个人记账工具",
                    size=11,
                    color=MUTED_COLOR,
                ),
            ],
            spacing=10,
        ),
    )

    header: list[ft.Control] = []
    if _page_width(page) >= 900:
        header.append(page_title("我的", "本地数据与隐私说明"))

    return ft.Column(
        [
            *header,
            profile_card,
            section_title("数据管理"),
            _group(data_rows),
            section_title("数据备份"),
            backup_card,
            section_title("平台分布"),
            platform_card,
            section_title("隐私与安全"),
            about_card,
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )