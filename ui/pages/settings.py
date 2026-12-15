from __future__ import annotations

import asyncio
from pathlib import Path

import flet as ft

from service.stats_service import platform_summary, summarize
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    AppState,
    format_money,
    load_bills,
    page_title,
    section_title,
)
from utils.exporter import DEFAULT_BACKUP_DIR, backup_database


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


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
        except Exception as exc:
            backup_text.value = f"备份失败：{exc}"
            backup_text.color = EXPENSE_COLOR
        else:
            backup_text.value = f"已备份到：{target}"
            backup_text.color = INCOME_COLOR
        finally:
            backup_button.disabled = False
            page.update()

    backup_button = ft.FilledButton(
        "立即备份",
        icon=ft.Icons.STORAGE,
        on_click=run_backup,
        height=44,
    )

    header: list[ft.Control] = []
    if _page_width(page) >= 900:
        header.append(page_title("我的", "本地数据与隐私说明"))

    return ft.Column(
        [
            *header,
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
            section_title("数据备份"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(
                    [
                        ft.Text(backup_hint, size=12, color=MUTED_COLOR),
                        backup_button,
                        backup_text,
                        ft.Text(
                            "备份保存在 data/backups/，最多保留最近 10 份；"
                            "该目录已加入 .gitignore。",
                            size=11,
                            color=MUTED_COLOR,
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
                    "AI 分析仅在点击后调用，默认只发送聚合统计与商户/商品名称，"
                    "不含单号、备注、账号与精确时间；可在 .env 关闭商户名称。\n"
                    "数据库、备份、导出与 .env 均已加入 .gitignore，避免误提交。",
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