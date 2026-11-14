from __future__ import annotations

import flet as ft

from ui.components.common import (
    MUTED_COLOR,
    AppState,
    empty_state,
    page_title,
    section_title,
)


def build(page: ft.Page, state: AppState) -> ft.Control:
    return ft.Column(
        [
            page_title("AI 分析", "尚未启用"),
            empty_state(
                "AI 分析功能还在规划中，当前版本不调用任何外部模型。",
                icon=ft.Icons.SMART_TOY,
            ),
            section_title("为什么暂不启用"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Text(
                    "AI 分析需要把账单内容发送给第三方模型服务，而账单包含真实的"
                    "消费时间、金额、商户等隐私信息。启用前必须先明确：\n"
                    "1. 发送哪些字段（默认只发送聚合结果，不发送原始单号）；\n"
                    "2. 使用哪家模型服务、数据是否留存；\n"
                    "3. 是否允许用户逐次确认。\n\n"
                    "在此之前，统计页和明细页已经能覆盖大部分查看需求。",
                    size=12,
                    color=MUTED_COLOR,
                ),
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )