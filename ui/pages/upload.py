from __future__ import annotations

import asyncio
import sqlite3
import tempfile
from pathlib import Path

import flet as ft

from service.bill_service import import_bill
from utils.exceptions import BillParseError, DBError
from ui.components.common import (
    DIVIDER,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    PLATFORM_OPTIONS,
    PRIMARY,
    PRIMARY_WEAK,
    RADIUS_CARD,
    RADIUS_INPUT,
    SHADOW_SOFT,
    SURFACE,
    SURFACE_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    AppState,
    format_money,
    page_title,
    show_snack,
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


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def _step_header(index: int, title: str) -> ft.Control:
    badge = ft.Container(
        width=24,
        height=24,
        border_radius=12,
        bgcolor=PRIMARY_WEAK,
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            str(index), size=13, weight=ft.FontWeight.W_600, color=PRIMARY
        ),
    )
    return ft.Row(
        [badge, ft.Text(title, size=14, weight=ft.FontWeight.W_600,
                        color=TEXT_PRIMARY)],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _divider() -> ft.Control:
    return ft.Container(height=1, bgcolor=DIVIDER)


def build(page: ft.Page, state: AppState) -> ft.Control:
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    selected = {"path": "", "platform": PLATFORM_OPTIONS[0][0]}

    # ---- 平台选择 chips ----
    platform_chip_ctrls: dict[str, tuple[ft.Container, ft.Text]] = {}

    def select_platform(value: str) -> None:
        selected["platform"] = value
        for key, (chip, text) in platform_chip_ctrls.items():
            on = key == value
            chip.bgcolor = PRIMARY_WEAK if on else SURFACE_MUTED
            text.color = PRIMARY if on else TEXT_SECONDARY
            text.weight = (
                ft.FontWeight.W_600 if on else ft.FontWeight.NORMAL
            )
        page.update()

    platform_chips: list[ft.Control] = []
    for key, text in PLATFORM_OPTIONS:
        on = key == selected["platform"]
        label = ft.Text(
            text,
            size=14,
            color=PRIMARY if on else TEXT_SECONDARY,
            weight=ft.FontWeight.W_600 if on else ft.FontWeight.NORMAL,
        )
        chip = ft.Container(
            padding=ft.Padding(left=18, top=9, right=18, bottom=9),
            border_radius=999,
            bgcolor=PRIMARY_WEAK if on else SURFACE_MUTED,
            on_click=lambda e, k=key: select_platform(k),
            content=label,
        )
        platform_chip_ctrls[key] = (chip, label)
        platform_chips.append(chip)

    file_name_text = ft.Text(
        "尚未选择文件",
        size=12,
        color=MUTED_COLOR,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
        text_align=ft.TextAlign.CENTER,
    )
    result_text = ft.Text("", size=13, text_align=ft.TextAlign.CENTER)
    import_button = ft.FilledButton(
        "开始导入",
        icon=ft.Icons.CLOUD_UPLOAD,
        disabled=True,
        height=48,
        width=280,
        style=ft.ButtonStyle(bgcolor=PRIMARY, color=ft.Colors.WHITE),
    )
    progress_bar = ft.ProgressBar(
        value=None, color=PRIMARY, bgcolor="#E5E7EB", width=280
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
        progress_bar.value = None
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
                platform=selected["platform"],
                db_path=state.db_path,
                progress=on_progress,
            )
        except Exception as exc:  # noqa: BLE001
            progress_box.visible = False
            result_text.value = _friendly_error(exc)
            result_text.color = EXPENSE_COLOR
            show_snack(page, "导入失败", "error")
        else:
            progress_bar.value = 1.0
            progress_text.value = "导入完成"
            result_text.value = (
                f"导入完成：新增 {stats['inserted']} 条，"
                f"重复 {stats['duplicated']} 条，无效 {stats['skipped']} 条"
            )
            result_text.color = INCOME_COLOR
            show_snack(page, "导入完成", "success")
        finally:
            stop["v"] = True
            await poll_task
            import_button.disabled = False
            page.update()

    import_button.on_click = run_import

    # ---- 上传/导入卡（三步流程）----
    upload_area = ft.Container(
        padding=ft.Padding(left=16, top=20, right=16, bottom=20),
        border_radius=RADIUS_INPUT,
        bgcolor=SURFACE_MUTED,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.UPLOAD_FILE, size=34, color=PRIMARY),
                ft.FilledTonalButton(
                    "选择文件", icon=ft.Icons.ATTACH_FILE,
                    on_click=pick_file, height=44,
                ),
                file_name_text,
            ],
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    import_card = ft.Container(
        padding=18,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Column(
            [
                _step_header(1, "选择账单平台"),
                ft.Row(platform_chips, spacing=10, wrap=True),
                _divider(),
                _step_header(2, "选择账单文件"),
                upload_area,
                ft.Text(
                    "支持微信 / 支付宝导出的 CSV、XLSX 文件",
                    size=12,
                    color=MUTED_COLOR,
                    text_align=ft.TextAlign.CENTER,
                ),
                _divider(),
                _step_header(3, "开始导入"),
                ft.Row(
                    [import_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                progress_box,
                result_text,
            ],
            spacing=14,
        ),
    )

    help_card = ft.Container(
        padding=16,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
        content=ft.Column(
            [
                ft.Text(
                    "1. 在微信 / 支付宝中导出账单，选择 CSV 或 XLSX。\n"
                    "2. 选择平台与文件后，点击「开始导入」。\n"
                    "3. 交易单号唯一的记录会自动去重，重复导入不会产生重复数据。",
                    size=13,
                    color=TEXT_SECONDARY,
                ),
                _divider(),
                ft.Text(
                    f"当前数据库：{Path(state.db_path).resolve()}",
                    size=11,
                    color=MUTED_COLOR,
                    selectable=True,
                ),
            ],
            spacing=12,
        ),
    )

    header: list[ft.Control] = []
    if _page_width(page) >= 900:
        header.append(page_title("账单导入", "支持微信 / 支付宝导出的 CSV、XLSX"))

    return ft.Column(
        [
            *header,
            import_card,
            ft.Text(
                "导入说明",
                size=16,
                weight=ft.FontWeight.W_600,
                color=TEXT_PRIMARY,
            ),
            help_card,
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )