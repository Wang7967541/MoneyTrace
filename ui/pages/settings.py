from __future__ import annotations

from pathlib import Path

import flet as ft

from service.stats_service import platform_summary, summarize
from ui.components.common import (
    MUTED_COLOR,
    AppState,
    format_money,
    load_bills,
    page_title,
    section_title,
)


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)
    summary = summarize(bills)
    platforms = platform_summary(bills)

    db_file = Path(state.db_path)
    size_kb = db_file.stat().st_size / 1024 if db_file.exists() else 0.0

    platform_controls = (
        [
            ft.Row(
                [
                    ft.Text(str(row["platform"]), size=13, weight=ft.FontWeight.W_600),
                    ft.Text(
                        f'{int(row["count"])} 笔 · 收入 {format_money(row["income"])}'
                        f' · 支出 {format_money(row["expense"])}',
                        size=11,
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

    return ft.Column(
        [
            page_title("设置", "本地数据与隐私说明"),
            section_title("数据存储"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(
                    [
                        _info_row("数据库路径", str(db_file.resolve())),
                        _info_row("文件大小", f"{size_kb:,.1f} KB"),
                        _info_row("记录总数", f'{summary["count"]} 笔'),
                        _info_row(
                            "时间范围",
                            f'{summary["start"] or "—"} ~ {summary["end"] or "—"}',
                        ),
                    ],
                    spacing=10,
                ),
            ),
            section_title("平台分布"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(platform_controls, spacing=8),
            ),
            section_title("隐私说明"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Text(
                    "所有账单数据只保存在本机 SQLite 文件中，应用不会自动上传。\n"
                    "AI 分析尚未启用；将来启用时会明确提示哪些内容会发送给模型服务。\n"
                    "数据库文件已加入 .gitignore，避免误提交到代码仓库。",
                    size=12,
                    color=MUTED_COLOR,
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )


def _info_row(label: str, value: str) -> ft.Control:
    return ft.Row(
        [
            ft.Text(label, size=12, color=MUTED_COLOR, width=90),
            ft.Text(value, size=12, selectable=True, expand=True),
        ],
        spacing=12,
    )