from __future__ import annotations

import asyncio

import flet as ft

from service.ai_service import analyze_bills, ask_bills, get_ai_status
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    PRIMARY,
    PRIMARY_WEAK,
    RADIUS_CARD,
    SHADOW_SOFT,
    SURFACE,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    AppState,
    page_title,
)
from utils.exceptions import AIError


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def _avatar(size: float = 34) -> ft.Control:
    return ft.Container(
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor=PRIMARY_WEAK,
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(ft.Icons.SMART_TOY, size=size * 0.5, color=PRIMARY),
    )


def _ai_bubble(content: ft.Control) -> ft.Control:
    """AI 消息气泡：左侧头像 + 白色卡片气泡。"""
    return ft.Row(
        [
            _avatar(),
            ft.Container(
                expand=True,
                content=ft.Container(
                    padding=12,
                    border_radius=RADIUS_CARD,
                    bgcolor=SURFACE,
                    shadow=SHADOW_SOFT,
                    content=content,
                ),
            ),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def _user_bubble(text: str) -> ft.Control:
    """用户消息气泡：右对齐、主色气泡。"""
    return ft.Row(
        [
            ft.Container(expand=True),
            ft.Container(
                padding=12,
                border_radius=RADIUS_CARD,
                bgcolor=PRIMARY,
                content=ft.Text(text, size=14, color="#FFFFFF"),
            ),
        ],
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def build(page: ft.Page, state: AppState) -> ft.Control:
    status = get_ai_status()
    configured = bool(status["configured"])

    messages = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def _add(bubble: ft.Control) -> None:
        messages.controls.append(bubble)
        page.update()

    def _replace_last(bubble: ft.Control) -> None:
        if messages.controls:
            messages.controls[-1] = bubble
        else:
            messages.controls.append(bubble)
        page.update()

    # ---- 顶部助手卡 ----
    if configured:
        status_text = f"已连接 {status['model']}"
        status_color = INCOME_COLOR
    else:
        status_text = "未配置模型（在 .env 填写 AI_API_KEY 后可用）"
        status_color = EXPENSE_COLOR

    header = ft.Container(
        padding=14,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Row(
            [
                _avatar(44),
                ft.Column(
                    [
                        ft.Text(
                            "AI 记账助手",
                            size=16,
                            weight=ft.FontWeight.W_600,
                            color=TEXT_PRIMARY,
                        ),
                        ft.Text(status_text, size=12, color=status_color),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    # ---- 欢迎消息 ----
    messages.controls.append(
        _ai_bubble(
            ft.Column(
                [
                    ft.Text(
                        "你好，我是你的 AI 记账助手",
                        size=14,
                        weight=ft.FontWeight.W_600,
                        color=TEXT_PRIMARY,
                    ),
                    ft.Text(
                        "可以帮你分析消费、发现省钱空间；点下面的建议开始，"
                        "或直接问我关于账单的问题。",
                        size=13,
                        color=TEXT_SECONDARY,
                    ),
                ],
                spacing=4,
            )
        )
    )

    # ---- 输入栏 ----
    input_field = ft.TextField(
        hint_text="问问你的账单，如：本月花了多少？",
        border=ft.NoInputBorder(),
        filled=True,
        fill_color=SURFACE,
        content_padding=ft.Padding(left=14, top=10, right=14, bottom=10),
        text_size=14,
        color=TEXT_PRIMARY,
        expand=True,
    )

    async def ask(question: str | None = None, e=None) -> None:
        q = (question if question is not None else input_field.value) or ""
        q = q.strip()
        if not q:
            return
        input_field.value = ""
        _add(_user_bubble(q))
        _add(_ai_bubble(ft.Text("正在查询账单…", size=13, color=MUTED_COLOR)))
        if not configured:
            _replace_last(
                _ai_bubble(
                    ft.Text(
                        "未配置模型，无法回答。请在项目根目录 .env 填写 AI_API_KEY。",
                        size=13,
                        color=EXPENSE_COLOR,
                    )
                )
            )
            return
        try:
            result = await asyncio.to_thread(ask_bills, q, state.db_path)
        except AIError as exc:
            _replace_last(
                _ai_bubble(
                    ft.Text(f"查询失败：{exc}", size=13, color=EXPENSE_COLOR)
                )
            )
            return
        except Exception as exc:  # noqa: BLE001
            _replace_last(
                _ai_bubble(
                    ft.Text(
                        f"查询失败：{type(exc).__name__}: {exc}",
                        size=13,
                        color=EXPENSE_COLOR,
                    )
                )
            )
            return

        body = ft.Column(
            [
                ft.Text(
                    result.answer,
                    size=13,
                    color=TEXT_PRIMARY,
                    selectable=True,
                ),
                ft.ExpansionTile(
                    title=ft.Text(
                        f"依据的数据（{result.range_label}）",
                        size=12,
                        color=MUTED_COLOR,
                    ),
                    controls=[
                        ft.Container(
                            padding=8,
                            content=ft.Text(
                                result.sent_summary or "（无）",
                                size=11,
                                color=MUTED_COLOR,
                                selectable=True,
                            ),
                        )
                    ],
                ),
            ],
            spacing=6,
        )
        _replace_last(_ai_bubble(body))

    async def run_analysis(e=None) -> None:
        run_button.disabled = True
        _add(_user_bubble("帮我分析一下我的消费"))
        _add(_ai_bubble(ft.Text("正在分析账单…", size=13, color=MUTED_COLOR)))
        page.update()
        try:
            analysis = await asyncio.to_thread(analyze_bills, state.db_path)
        except AIError as exc:
            _replace_last(
                _ai_bubble(ft.Text(f"分析失败：{exc}", size=13, color=EXPENSE_COLOR))
            )
        except Exception as exc:  # noqa: BLE001
            _replace_last(
                _ai_bubble(
                    ft.Text(
                        f"分析失败：{type(exc).__name__}: {exc}",
                        size=13,
                        color=EXPENSE_COLOR,
                    )
                )
            )
        else:
            _replace_last(
                _ai_bubble(
                    ft.Column(
                        [
                            ft.Text(
                                analysis.content,
                                size=13,
                                color=TEXT_PRIMARY,
                                selectable=True,
                            ),
                            ft.ExpansionTile(
                                title=ft.Text(
                                    "查看发送给模型的内容",
                                    size=12,
                                    color=MUTED_COLOR,
                                ),
                                controls=[
                                    ft.Container(
                                        padding=8,
                                        content=ft.Text(
                                            analysis.sent_summary,
                                            size=11,
                                            color=MUTED_COLOR,
                                            selectable=True,
                                        ),
                                    )
                                ],
                            ),
                        ],
                        spacing=6,
                    )
                )
            )
        finally:
            run_button.disabled = False
            page.update()

    run_button = ft.FilledButton(
        "生成消费分析",
        icon=ft.Icons.AUTO_AWESOME,
        on_click=run_analysis,
        disabled=not configured,
        height=44,
        style=ft.ButtonStyle(bgcolor=PRIMARY, color="#FFFFFF"),
    )

    def _chip(label: str, question: str) -> ft.Control:
        return ft.Container(
            padding=ft.Padding(left=12, top=7, right=12, bottom=7),
            border_radius=999,
            bgcolor=PRIMARY_WEAK,
            on_click=lambda e: page.run_task(ask, question),
            content=ft.Text(label, size=13, color=PRIMARY),
        )

    chips = ft.Row(
        [
            _chip("本月花在哪", "本月花在哪？各类支出占比如何？"),
            _chip("省钱建议", "根据我的账单，给我一些省钱建议。"),
            _chip("收支对比", "帮我对比最近几个月的收入和支出。"),
        ],
        spacing=8,
        wrap=True,
    )

    input_bar = ft.Container(
        padding=ft.Padding(left=8, top=8, right=8, bottom=8),
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Row(
            [
                input_field,
                ft.IconButton(
                    ft.Icons.SEND_ROUNDED,
                    icon_color=PRIMARY,
                    icon_size=20,
                    tooltip="发送",
                    on_click=lambda e: page.run_task(ask, None, e),
                ),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    header_controls: list[ft.Control] = []
    if _page_width(page) >= 900:
        header_controls.append(page_title("AI 分析", "对话式 AI 记账助手"))

    return ft.Column(
        [
            *header_controls,
            header,
            chips,
            messages,
            ft.Text(
                "AI 仅接收脱敏聚合统计，不上传交易单号、备注、账号与精确时间。",
                size=11,
                color=MUTED_COLOR,
            ),
            input_bar,
        ],
        spacing=12,
        expand=True,
    )