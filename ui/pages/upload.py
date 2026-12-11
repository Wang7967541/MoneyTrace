from __future__ import annotations

import asyncio
import sqlite3
import tempfile
from pathlib import Path

import flet as ft

from service.bill_service import import_bill
from utils.exceptions import BillParseError, DBError
from ui.components.common import (
    BRAND_END,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    PLATFORM_OPTIONS,
    TEXT_PRIMARY,
    AppState,
    empty_state,
    page_title,
    section_title,
)


def _materialize_picked_file(picked) -> tuple[str, str]:
    """把文件选择结果转成本地可读路径。

    Web 端浏览器出于安全限制不返回本地路径，只返回文件内容；
    此时写入临时文件，交给解析器按普通文件处理。
    """
    if picked.path:
        return str(picked.path), ""

    raw = picked.bytes
    if not raw:
        return "", "浏览器未返回文件内容，请重新选择。"

    suffix = Path(picked.name or "").suffix or ".csv"
    target = Path(tempfile.mkdtemp(prefix="moneytrace_")) / f"upload{suffix}"
    target.write_bytes(bytes(raw))
    return str(target), ""


def _friendly_error(exc: Exception) -> str:
    """把导入异常转成用户可读的中文失败原因。"""
    if isinstance(exc, BillParseError):
        return (
            f"导入失败：账单解析失败（{exc}）。"
            "请确认所选平台与文件一致，且为平台导出的原始账单文件。"
        )
    if isinstance(exc, FileNotFoundError):
        return "导入失败：文件不存在或已失效，请重新选择文件。"
    if isinstance(exc, DBError):
        return f"导入失败：数据库写入失败（{exc}）。"
    if isinstance(exc, sqlite3.Error):
        return f"导入失败：数据库错误（{exc}）。"
    if isinstance(exc, ValueError):
        return f"导入失败：{exc}"
    return f"导入失败：{exc}"


def _flow_arrow() -> ft.Control:
    return ft.Row(
        [ft.Icon(ft.Icons.ARROW_DOWNWARD, color=BRAND_END, size=22)],
        alignment=ft.MainAxisAlignment.CENTER,
    )


def build(page: ft.Page, state: AppState) -> ft.Control:
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    selected = {"path": ""}

    platform_dropdown = ft.Dropdown(
        label="选择账单平台",
        value=PLATFORM_OPTIONS[0][0],
        options=[
            ft.DropdownOption(key=key, text=text)
            for key, text in PLATFORM_OPTIONS
        ],
        dense=True,
        width=280,
    )

    file_name_text = ft.Text(
        "尚未选择文件",
        size=12,
        color=MUTED_COLOR,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
        expand=True,
    )
    result_text = ft.Text("", size=12, text_align=ft.TextAlign.CENTER)
    import_button = ft.FilledButton(
        "开始导入",
        icon=ft.Icons.CLOUD_UPLOAD,
        disabled=True,
        height=48,
        width=280,
        style=ft.ButtonStyle(
            bgcolor=BRAND_END,
            color=ft.Colors.WHITE,
        ),
    )
    progress_bar = ft.ProgressBar(
        value=None, color=BRAND_END, bgcolor="#E5E7EB", width=280
    )
    progress_text = ft.Text("", size=12, color=MUTED_COLOR)
    progress_box = ft.Column(
        [progress_text, progress_bar],
        spacing=6,
        width=280,
        visible=False,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    async def pick_file(e=None) -> None:
        files = await file_picker.pick_files(
            dialog_title="选择账单文件",
            allowed_extensions=["csv", "xlsx"],
            with_data=True,
        )
        if not files:
            return

        picked = files[0]
        path, error = _materialize_picked_file(picked)
        selected["path"] = path
        file_name_text.value = picked.name or Path(path).name or "已选择文件"
        file_name_text.color = TEXT_PRIMARY if path else MUTED_COLOR
        import_button.disabled = not bool(path)
        result_text.value = error
        result_text.color = EXPENSE_COLOR
        page.update()

    async def run_import(e=None) -> None:
        path = selected["path"]
        if not path:
            return

        import_button.disabled = True
        result_text.value = ""
        progress_box.visible = True
        progress_bar.value = None          # 不确定进度（滚动），解析期间用
        progress_text.value = "正在读取并解析账单…"
        progress_text.color = MUTED_COLOR
        page.update()

        prog = {"pct": 0, "msg": "正在读取并解析账单…"}
        stop = {"v": False}

        def on_progress(percent: int, message: str) -> None:
            prog["pct"] = percent
            prog["msg"] = message

        async def poll() -> None:
            while not stop["v"]:
                if prog["pct"] > 0:
                    progress_bar.value = min(1.0, prog["pct"] / 100.0)
                progress_text.value = prog["msg"]
                try:
                    page.update()
                except Exception:
                    pass
                await asyncio.sleep(0.1)

        poll_task = asyncio.create_task(poll())
        try:
            stats = await asyncio.to_thread(
                import_bill,
                path,
                platform=platform_dropdown.value,
                db_path=state.db_path,
                progress=on_progress,
            )
        except Exception as exc:
            progress_box.visible = False
            result_text.value = _friendly_error(exc)
            result_text.color = EXPENSE_COLOR
        else:
            progress_bar.value = 1.0
            progress_text.value = "导入完成"
            result_text.value = (
                f"导入完成：新增 {stats['inserted']} 条，"
                f"重复 {stats['duplicated']} 条，无效 {stats['skipped']} 条"
            )
            result_text.color = INCOME_COLOR
        finally:
            stop["v"] = True
            await poll_task
            import_button.disabled = False
            page.update()

    import_button.on_click = run_import

    import_flow = ft.Container(
        padding=20,
        border_radius=24,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=["#E6FFFB", "#EAF2FF"],
        ),
        content=ft.Column(
            [
                ft.Text(
                    "导入流程",
                    size=14,
                    weight=ft.FontWeight.W_600,
                    color=TEXT_PRIMARY,
                ),
                ft.Row(
                    [platform_dropdown],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                _flow_arrow(),
                ft.Row(
                    [
                        ft.FilledTonalButton(
                            "选择文件",
                            icon=ft.Icons.UPLOAD_FILE,
                            on_click=pick_file,
                            height=44,
                        ),
                        file_name_text,
                    ],
                    spacing=12,
                ),
                _flow_arrow(),
                ft.Row(
                    [import_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                progress_box,
                result_text,
            ],
            spacing=12,
        ),
    )

    return ft.Column(
        [
            page_title("账单导入", "支持微信 / 支付宝导出的 CSV、XLSX"),
            import_flow,
            section_title("导入说明"),
            ft.Text(
                "1. 在微信 / 支付宝中导出账单，选择 CSV 或 XLSX。\n"
                "2. 选择平台和文件后，点击「开始导入」。\n"
                "3. 交易单号唯一的记录会自动去重，重复导入不会产生重复数据。",
                size=12,
                color=MUTED_COLOR,
            ),
            empty_state(
                f"当前数据库：{Path(state.db_path).resolve()}",
                icon=ft.Icons.STORAGE,
            ),
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )