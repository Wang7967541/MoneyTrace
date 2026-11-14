from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import flet as ft

from service.bill_service import import_bill
from ui.components.common import (
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    PLATFORM_OPTIONS,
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


def build(page: ft.Page, state: AppState) -> ft.Control:
    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    platform_dropdown = ft.Dropdown(
        label="账单平台",
        value=PLATFORM_OPTIONS[0][0],
        options=[
            ft.DropdownOption(key=key, text=text) for key, text in PLATFORM_OPTIONS
        ],
        dense=True,
    )

    selected_path = ft.Text("尚未选择文件", size=12, color=MUTED_COLOR, max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS)
    result_text = ft.Text("", size=12)
    import_button = ft.FilledButton(
        "开始导入",
        icon=ft.Icons.CLOUD_UPLOAD,
        disabled=True,
        height=44,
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
        selected_path.value = path or (picked.name or "未选择文件")
        import_button.disabled = not bool(path)
        result_text.value = error
        result_text.color = EXPENSE_COLOR
        page.update()

    async def run_import(e=None) -> None:
        path = (selected_path.value or "").strip()
        if not path or path == "尚未选择文件":
            return

        import_button.disabled = True
        result_text.value = "正在导入…"
        result_text.color = MUTED_COLOR
        page.update()

        try:
            stats = await asyncio.to_thread(
                import_bill,
                path,
                platform=platform_dropdown.value,
                db_path=state.db_path,
            )
        except Exception as exc:
            result_text.value = f"导入失败：{exc}"
            result_text.color = EXPENSE_COLOR
        else:
            result_text.value = (
                f"导入完成：新增 {stats['inserted']} 条，"
                f"重复 {stats['duplicated']} 条，无效 {stats['skipped']} 条"
            )
            result_text.color = INCOME_COLOR
        finally:
            import_button.disabled = False
            page.update()

    return ft.Column(
        [
            page_title("上传账单", "支持微信 / 支付宝导出的 CSV、XLSX"),
            ft.Container(
                padding=16,
                border_radius=12,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Column(
                    [
                        ft.Row(
                            [
                                ft.FilledTonalButton(
                                    "选择文件",
                                    icon=ft.Icons.UPLOAD_FILE,
                                    on_click=pick_file,
                                    height=44,
                                ),
                                ft.Container(expand=True),
                                ft.Container(platform_dropdown, width=180),
                            ],
                            spacing=12,
                        ),
                        selected_path,
                        import_button,
                        result_text,
                    ],
                    spacing=12,
                ),
            ),
            section_title("导入说明"),
            ft.Text(
                "1. 在微信 / 支付宝中导出账单，选择 CSV 或 XLSX。\n"
                "2. 选择对应平台后点击「开始导入」。\n"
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