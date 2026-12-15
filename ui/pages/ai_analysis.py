from __future__ import annotations

import asyncio

import flet as ft

from service.ai_service import analyze_bills, get_ai_status
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    AppState,
    page_title,
    section_title,
)
from utils.exceptions import AIError


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def build(page: ft.Page, state: AppState) -> ft.Control:
    status = get_ai_status()

    result_text = ft.Text("尚未开始分析。", size=13, selectable=True)
    sent_text = ft.Text(
        "点击分析后，这里会显示实际发送给模型的内容。",
        size=11,
        color=MUTED_COLOR,
        selectable=True,
    )

    async def run_analysis(e=None) -> None:
        run_button.disabled = True
        result_text.value = "正在分析…"
        result_text.color = MUTED_COLOR
        page.update()

        try:
            analysis = await asyncio.to_thread(analyze_bills, state.db_path)
        except AIError as exc:
            result_text.value = f"分析失败：{exc}"
            result_text.color = EXPENSE_COLOR
        except Exception as exc:
            result_text.value = f"分析失败：{type(exc).__name__}: {exc}"
            result_text.color = EXPENSE_COLOR
        else:
            result_text.value = analysis.content
            result_text.color = None
            sent_text.value = analysis.sent_summary
            sent_text.color = MUTED_COLOR
        finally:
            run_button.disabled = False
            page.update()

    run_button = ft.FilledButton(
        "开始分析",
        icon=ft.Icons.SMART_TOY,
        on_click=run_analysis,
        disabled=not status["configured"],
        height=44,
    )

    if status["configured"]:
        scope = (
            "发送商户/商品名称"
            if status["send_merchant_details"]
            else "仅发送聚合统计"
        )
        status_text = (
            f"已配置：{status['model']} @ {status['base_url']}（{scope}）"
        )
        status_color = INCOME_COLOR
    else:
        status_text = (
            "未配置模型。复制 .env.example 为 .env 并填写 AI_API_KEY，"
            "重启应用后即可使用。API Key 只保存在本地 .env，不会上传。"
        )
        status_color = EXPENSE_COLOR

    header: list[ft.Control] = []
    if _page_width(page) >= 900:
        header.append(page_title("AI 分析", "基于聚合统计生成消费建议"))

    return ft.Column(
        [
            *header,
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(
                    [
                        ft.Text(status_text, size=12, color=status_color),
                        run_button,
                    ],
                    spacing=12,
                ),
            ),
            section_title("分析结果"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=result_text,
            ),
            section_title("发送给模型的内容"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=sent_text,
            ),
            section_title("隐私说明"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Text(
                    "不会发送交易单号、备注、对方账号和精确交易时间。\n"
                    "默认发送聚合统计与商户/商品名称；如需最小化，可在 .env 中设置 "
                    "AI_SEND_MERCHANT_DETAILS=false。\n"
                    "分析结果只展示在界面上，不会写回数据库。",
                    size=12,
                    color=MUTED_COLOR,
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )