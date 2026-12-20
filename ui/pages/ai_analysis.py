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
from utils.config import save_ai_config
from utils.exceptions import AIError
from utils.user_settings import (
    add_ai_usage,
    get_ai_history,
    get_ai_usage_total,
    save_ai_history,
)

# 服务商预设：(显示名, Base URL, 建议模型)；以各家官方文档为准
PRESETS: list[tuple[str, str, str]] = [
    ("DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat"),
    ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("通义千问", "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    ("Moonshot", "https://api.moonshot.cn/v1", "moonshot-v1-8k"),
    ("智谱 GLM", "https://open.bigmodel.cn/api/paas/v4", "glm-4"),
    ("硅基流动", "https://api.siliconflow.cn/v1", ""),
    ("Ollama", "http://localhost:11434/v1", "qwen2.5"),
]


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


def _ai_message(
    text: str,
    detail: str | None = None,
    range_label: str | None = None,
    tokens: int = 0,
) -> ft.Control:
    column: list[ft.Control] = [
        ft.Text(text, size=13, color=TEXT_PRIMARY, selectable=True)
    ]
    if detail:
        column.append(
            ft.ExpansionTile(
                title=ft.Text(
                    f"依据的数据（{range_label}）"
                    if range_label
                    else "依据的数据",
                    size=12,
                    color=MUTED_COLOR,
                ),
                controls=[
                    ft.Container(
                        padding=8,
                        content=ft.Text(
                            detail, size=11, color=MUTED_COLOR, selectable=True
                        ),
                    )
                ],
            )
        )
    if tokens:
        column.append(
            ft.Text(f"本次消耗 {tokens} tokens", size=11, color=MUTED_COLOR)
        )
    return _ai_bubble(ft.Column(column, spacing=6))


def build(page: ft.Page, state: AppState) -> ft.Control:
    status = get_ai_status()
    configured = bool(status["configured"])
    session_usage = get_ai_usage_total()
    history: list = list(get_ai_history())

    messages = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)

    def _persist() -> None:
        save_ai_history(history)

    def _add(bubble: ft.Control) -> None:
        messages.controls.append(bubble)
        page.update()

    def _replace_last(bubble: ft.Control) -> None:
        if messages.controls:
            messages.controls[-1] = bubble
        else:
            messages.controls.append(bubble)
        page.update()

    status_text = ft.Text(
        f"已连接 {status['model']}"
        if configured
        else "未配置模型（点此配置接口）",
        size=12,
        color=INCOME_COLOR if configured else EXPENSE_COLOR,
    )
    usage_text = ft.Text(
        f"累计消耗 {session_usage} tokens" if session_usage else "",
        size=11,
        color=MUTED_COLOR,
    )

    run_button = ft.FilledButton(
        "生成消费分析",
        icon=ft.Icons.AUTO_AWESOME,
        disabled=not configured,
        height=44,
        style=ft.ButtonStyle(bgcolor=PRIMARY, color="#FFFFFF"),
    )

    def _bump_usage(tokens: int) -> None:
        if tokens <= 0:
            return
        total = add_ai_usage(tokens)
        usage_text.value = f"累计消耗 {total} tokens"

    # ---- 接口配置弹窗 ----
    def open_api_config(e=None) -> None:
        current = get_ai_status()
        base_field = ft.TextField(
            label="接口地址 Base URL",
            value=str(current["base_url"]),
            text_size=13,
        )
        key_field = ft.TextField(
            label="API Key",
            password=True,
            hint_text="留空则不修改",
            text_size=13,
        )
        model_field = ft.TextField(
            label="模型", value=str(current["model"]), text_size=13
        )
        timeout_field = ft.TextField(
            label="超时（秒）",
            value=str(current.get("timeout", 60)),
            text_size=13,
        )
        merchant_switch = ft.Switch(
            label="发送商户 / 商品名称",
            value=bool(current.get("send_merchant_details", True)),
        )
        feedback = ft.Text("", size=12)

        def _apply_preset(ev, url: str, model_name: str) -> None:
            base_field.value = url
            if model_name:
                model_field.value = model_name
            page.update()

        preset_row = ft.Row(
            [
                ft.Container(
                    padding=ft.Padding(left=10, top=6, right=10, bottom=6),
                    border_radius=999,
                    bgcolor=PRIMARY_WEAK,
                    on_click=lambda ev, u=url, m=model_name: _apply_preset(
                        ev, u, m
                    ),
                    content=ft.Text(name, size=12, color=PRIMARY),
                )
                for name, url, model_name in PRESETS
            ],
            spacing=6,
            wrap=True,
        )

        def save_api(ev=None) -> None:
            nonlocal configured
            try:
                timeout_value = int(timeout_field.value or 60)
                save_ai_config(
                    base_url=base_field.value,
                    api_key=key_field.value,
                    model=model_field.value,
                    timeout=timeout_value,
                    send_merchant_details=bool(merchant_switch.value),
                )
            except Exception as exc:  # noqa: BLE001
                feedback.value = f"保存失败：{exc}"
                feedback.color = EXPENSE_COLOR
                page.update()
                return
            updated = get_ai_status()
            configured = bool(updated["configured"])
            status_text.value = (
                f"已连接 {updated['model']}"
                if configured
                else "未配置模型（点此配置接口）"
            )
            status_text.color = INCOME_COLOR if configured else EXPENSE_COLOR
            run_button.disabled = not configured
            page.pop_dialog()
            page.update()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("AI 接口配置"),
                content=ft.Column(
                    [
                        ft.Text(
                            "服务商预设（点击自动填地址与模型）",
                            size=12,
                            color=MUTED_COLOR,
                        ),
                        preset_row,
                        base_field,
                        key_field,
                        model_field,
                        timeout_field,
                        merchant_switch,
                        feedback,
                    ],
                    width=340,
                    tight=True,
                    spacing=10,
                    scroll=ft.ScrollMode.AUTO,
                ),
                actions=[
                    ft.TextButton(
                        "取消", on_click=lambda ev: page.pop_dialog()
                    ),
                    ft.FilledButton("保存", on_click=save_api),
                ],
            )
        )

    async def ask(question: str | None = None, e=None) -> None:
        q = (question if question is not None else input_field.value) or ""
        q = q.strip()
        if not q:
            return
        input_field.value = ""
        _add(_user_bubble(q))
        history.append({"role": "user", "text": q})
        _persist()
        _add(_ai_bubble(ft.Text("正在查询账单…", size=13, color=MUTED_COLOR)))

        if not configured:
            message = "未配置模型，无法回答。点上方助手卡片配置接口后重试。"
            _replace_last(_ai_bubble(ft.Text(message, size=13, color=EXPENSE_COLOR)))
            history.append({"role": "assistant", "text": message})
            _persist()
            return
        try:
            result = await asyncio.to_thread(ask_bills, q, state.db_path)
        except AIError as exc:
            message = f"查询失败：{exc}"
            _replace_last(_ai_bubble(ft.Text(message, size=13, color=EXPENSE_COLOR)))
            history.append({"role": "assistant", "text": message})
            _persist()
            return
        except Exception as exc:  # noqa: BLE001
            message = f"查询失败：{type(exc).__name__}: {exc}"
            _replace_last(_ai_bubble(ft.Text(message, size=13, color=EXPENSE_COLOR)))
            history.append({"role": "assistant", "text": message})
            _persist()
            return

        _replace_last(
            _ai_message(
                result.answer,
                detail=result.sent_summary,
                range_label=result.range_label,
                tokens=result.total_tokens,
            )
        )
        history.append(
            {
                "role": "assistant",
                "text": result.answer,
                "detail": result.sent_summary,
                "range_label": result.range_label,
                "tokens": result.total_tokens,
            }
        )
        _persist()
        _bump_usage(result.total_tokens)
        page.update()

    async def run_analysis(e=None) -> None:
        run_button.disabled = True
        _add(_user_bubble("帮我分析一下我的消费"))
        history.append({"role": "user", "text": "帮我分析一下我的消费"})
        _persist()
        _add(_ai_bubble(ft.Text("正在分析账单…", size=13, color=MUTED_COLOR)))
        page.update()
        try:
            analysis = await asyncio.to_thread(analyze_bills, state.db_path)
        except AIError as exc:
            message = f"分析失败：{exc}"
            _replace_last(_ai_bubble(ft.Text(message, size=13, color=EXPENSE_COLOR)))
            history.append({"role": "assistant", "text": message})
            _persist()
        except Exception as exc:  # noqa: BLE001
            message = f"分析失败：{type(exc).__name__}: {exc}"
            _replace_last(_ai_bubble(ft.Text(message, size=13, color=EXPENSE_COLOR)))
            history.append({"role": "assistant", "text": message})
            _persist()
        else:
            _replace_last(
                _ai_message(
                    analysis.content,
                    detail=analysis.sent_summary,
                    range_label=None,
                    tokens=analysis.total_tokens,
                )
            )
            history.append(
                {
                    "role": "assistant",
                    "text": analysis.content,
                    "detail": analysis.sent_summary,
                    "tokens": analysis.total_tokens,
                }
            )
            _persist()
            _bump_usage(analysis.total_tokens)
        finally:
            run_button.disabled = not configured
            page.update()

    run_button.on_click = run_analysis

    # ---- 顶部助手卡（点击配置接口）----
    header = ft.Container(
        padding=14,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        on_click=open_api_config,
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
                        status_text,
                        usage_text,
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Icon(
                    ft.Icons.SETTINGS_OUTLINED, size=20, color=MUTED_COLOR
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

    # ---- 历史对话 ----
    for item in history:
        if item.get("role") == "user":
            messages.controls.append(_user_bubble(str(item.get("text", ""))))
        else:
            messages.controls.append(
                _ai_message(
                    str(item.get("text", "")),
                    detail=item.get("detail"),
                    range_label=item.get("range_label"),
                    tokens=int(item.get("tokens", 0) or 0),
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