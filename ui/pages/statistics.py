from __future__ import annotations

import math

import flet as ft
import flet.canvas as cv
import pandas as pd

from service.stats_service import summarize
from ui.components.common import (
    ACCENT_COLOR,
    EXPENSE_COLOR,
    INCOME_COLOR,
    MUTED_COLOR,
    PRIMARY,
    RADIUS_CARD,
    SHADOW_SOFT,
    SURFACE,
    TEXT_PRIMARY,
    AppState,
    empty_state,
    format_money,
    load_bills,
    metric_card,
    page_title,
    section_title,
)

CHART_HEIGHT = 200
LINE_COLOR = "#E5E7EB"
TIME_GROUPS = ["年", "月", "日"]
AXIS_TARGET_TICKS = 5  # 纵轴自适应目标刻度数
LABEL_SPACE = 18       # 柱顶金额文字预留高度
KEY_SPACE = 18         # 横轴分组标签高度
POINT_WIDTH = 56       # 折线图每个数据点的横向间距
PIE_DIMENSIONS = ["时间", "分类", "平台"]
# 扇形配色：柔和浅色、色相均匀分散（相邻扇区色相相差约 108°），
# 让分类较多时也能一眼区分，且整体偏浅不刺眼。
PIE_COLORS = [
    "#DF9090", "#A0DF90", "#90B0DF", "#DF90BF", "#CFDF90",
    "#90DFDF", "#CF90DF", "#DFBF90", "#90DFB0", "#A090DF",
]
MIN_PIE_DEG = 2.0  # 饼图极小扇区的最小可见角度(度)，避免颜色「消失」


def _page_width(page) -> float:
    width = getattr(page, "width", None)
    if isinstance(width, (int, float)):
        return float(width)
    return 390.0


def _aggregate(bills: pd.DataFrame, group: str) -> pd.DataFrame:
    if bills is None or bills.empty:
        return pd.DataFrame(columns=["key", "income", "expense"])

    data = bills.copy()
    times = data["trade_time"].astype(str)
    if group == "年":
        data["key"] = times.str.slice(0, 4)
    elif group == "月":
        data["key"] = times.str.slice(0, 7)
    else:
        data["key"] = times.str.slice(0, 10)

    amount = pd.to_numeric(data["amount"], errors="coerce").fillna(0.0)
    data["income"] = amount.where(data["income_expense"] == "收入", 0.0)
    data["expense"] = amount.where(data["income_expense"] == "支出", 0.0)

    return (
        data.groupby("key", as_index=False)
        .agg(income=("income", "sum"), expense=("expense", "sum"))
        .sort_values("key")
    )



def _nice_axis(
    max_value: float, target_ticks: int = AXIS_TARGET_TICKS
) -> tuple[float, float, list[float]]:
    """按数据最大值挑选「漂亮」的纵轴步长(1/2/5×10ⁿ)。

    返回 (顶部刻度, 步长, 从顶到 0 的刻度列表)，使图既不顶格也不空旷。
    """
    if max_value <= 0:
        max_value = 1.0
    raw = max_value / target_ticks
    exponent = math.floor(math.log10(raw))
    base = raw / (10 ** exponent)
    if base <= 1:
        nice = 1.0
    elif base <= 2:
        nice = 2.0
    elif base <= 5:
        nice = 5.0
    else:
        nice = 10.0
    step = nice * (10 ** exponent)
    top = math.ceil(max_value / step) * step
    count = int(round(top / step))
    ticks = [top - i * step for i in range(count + 1)]
    return top, step, ticks


def _axis_label(value: float, step: float) -> str:
    """纵轴刻度标签：整步长显示整数(大数用万)，小步长保留对应小数位。"""
    if abs(value) < 1e-9:
        return "0"
    if step >= 1:
        if value >= 10000:
            return f"{value / 10000:.1f}万"
        return f"{value:,.0f}"
    decimals = max(1, -int(math.floor(math.log10(step))))
    return f"{value:.{decimals}f}"


def _axis_range(values: list[float]) -> tuple[float, float, list[float]]:
    """确定纵轴上限：若存在明显离群最大值(超过次大值 2 倍)，则按次大值定界，
    使多数数据清晰可见、个别超高柱截断展示；否则按真实最大值自适应。

    返回 (顶部刻度, 步长, 刻度列表)。
    """
    vals = sorted(v for v in values if v > 0)
    if not vals:
        return _nice_axis(1.0)
    max_v = vals[-1]
    if len(vals) >= 2:
        second = vals[-2]
        base = second if (second > 0 and max_v > second * 2.0) else max_v
    else:
        base = max_v
    return _nice_axis(base)


def _amount_text(value: float) -> str:
    """柱顶金额标注：保留真实金额，整数不带小数、非整数保留两位小数。"""
    if value >= 10000:
        return f"{value / 10000:.2f}万"
    if abs(value - round(value)) < 1e-9:
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def _legend() -> ft.Control:
    return ft.Row(
        [
            ft.Row(
                [
                    ft.Container(
                        width=10, height=10, bgcolor=INCOME_COLOR,
                        border_radius=2,
                    ),
                    ft.Text("收入", size=12, color=MUTED_COLOR),
                ],
                spacing=4,
            ),
            ft.Row(
                [
                    ft.Container(
                        width=10, height=10, bgcolor=EXPENSE_COLOR,
                        border_radius=2,
                    ),
                    ft.Text("支出", size=12, color=MUTED_COLOR),
                ],
                spacing=4,
            ),
        ],
        spacing=16,
    )


def _bar(value: float, top: float, plot_h: float, color) -> ft.Control:
    """单根柱：柱高按纵轴比例换算；超出纵轴上限时封顶并画截断标记+真实金额。"""
    if value <= 0:
        return ft.Column(
            [
                ft.Text("", size=8),
                ft.Container(width=12, height=0),
            ],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.END,
        )
    truncated = value > top + 1e-9
    bar_h = (min(value, top) / top * plot_h) if top > 0 else 0.0
    label = ("↑" + _amount_text(value)) if truncated else _amount_text(value)
    if truncated:
        bar_body: ft.Control = ft.Stack(
            [
                ft.Container(
                    width=12, height=bar_h, bgcolor=color, border_radius=3
                ),
                ft.Container(
                    width=12,
                    height=4,
                    bgcolor=ft.Colors.WHITE,
                    left=0,
                    top=max(0.0, bar_h - 4),
                ),
            ],
            width=12,
            height=bar_h,
        )
    else:
        bar_body = ft.Container(
            width=12, height=bar_h, bgcolor=color, border_radius=3
        )
    return ft.Column(
        [
            ft.Text(
                label,
                size=8,
                color=color,
                weight=ft.FontWeight.W_600,
                text_align=ft.TextAlign.CENTER,
            ),
            bar_body,
        ],
        spacing=2,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.END,
    )


def build_histogram(bills: pd.DataFrame, group: str) -> ft.Control:
    data = _aggregate(bills, group)
    if data.empty:
        return empty_state("暂无数据", icon=ft.Icons.BAR_CHART)

    bar_values = (
        [float(v) for v in data["income"]]
        + [float(v) for v in data["expense"]]
    )
    top, step, ticks = _axis_range(bar_values)

    plot_h = CHART_HEIGHT - LABEL_SPACE   # 柱体实际可用绘图高度
    # 柱基线距分组底部的高度：KEY_SPACE + 上下 spacing + 分隔线
    bottom_gap = KEY_SPACE + 5

    y_axis = ft.Column(
        [
            ft.Text(_axis_label(value, step), size=9, color=MUTED_COLOR)
            for value in ticks
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        height=plot_h,
        horizontal_alignment=ft.CrossAxisAlignment.END,
    )
    y_axis_wrap = ft.Column(
        [y_axis, ft.Container(height=bottom_gap)], spacing=0
    )
    vline = ft.Column(
        [
            ft.Container(width=1, height=plot_h, bgcolor=LINE_COLOR),
            ft.Container(height=bottom_gap),
        ],
        spacing=0,
    )

    groups: list[ft.Control] = []
    for _, row in data.iterrows():
        income = float(row["income"])
        expense = float(row["expense"])
        bars = ft.Row(
            [
                _bar(income, top, plot_h, INCOME_COLOR),
                _bar(expense, top, plot_h, EXPENSE_COLOR),
            ],
            spacing=4,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )
        groups.append(
            ft.Column(
                [
                    ft.Container(
                        height=CHART_HEIGHT,
                        alignment=ft.Alignment.BOTTOM_CENTER,
                        content=bars,
                    ),
                    ft.Container(height=1, bgcolor=LINE_COLOR),
                    ft.Container(
                        height=KEY_SPACE,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Text(
                            str(row["key"]),
                            size=9,
                            color=MUTED_COLOR,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ),
                ],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )

    plot = ft.Row(
        [
            y_axis_wrap,
            vline,
            ft.Container(
                content=ft.Row(
                    groups, spacing=16, scroll=ft.ScrollMode.AUTO
                ),
                expand=True,
            ),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.END,
    )

    return ft.Column([_legend(), plot], spacing=8)


def build_line_chart(bills: pd.DataFrame, group: str) -> ft.Control:
    data = _aggregate(bills, group)
    if data.empty:
        return empty_state("暂无数据", icon=ft.Icons.SHOW_CHART)

    bar_values = (
        [float(v) for v in data["income"]]
        + [float(v) for v in data["expense"]]
    )
    top, step, ticks = _axis_range(bar_values)

    plot_top = LABEL_SPACE
    plot_h = CHART_HEIGHT - LABEL_SPACE - KEY_SPACE
    plot_bottom = plot_top + plot_h

    n = len(data.index)
    step_x = POINT_WIDTH
    canvas_w = max(step_x, n * step_x)

    def point_x(i: int) -> float:
        return i * step_x + step_x / 2.0

    def point_y(value: float) -> float:
        clamped = min(value, top)
        return plot_bottom - clamped / top * plot_h

    shapes: list[cv.Shape] = [
        cv.Line(
            0, plot_bottom, canvas_w, plot_bottom,
            paint=ft.Paint(color=LINE_COLOR, stroke_width=1),
        )
    ]

    def add_series(values: list[float], color) -> None:
        points = [(point_x(i), point_y(v)) for i, v in enumerate(values)]
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            shapes.append(
                cv.Line(
                    x1, y1, x2, y2,
                    paint=ft.Paint(color=color, stroke_width=2),
                )
            )
        for (x, y), v in zip(points, values):
            truncated = v > top + 1e-9
            shapes.append(
                cv.Circle(
                    x, y, radius=3,
                    paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL),
                )
            )
            if truncated:
                shapes.append(
                    cv.Line(
                        x - 4, y - 4, x + 4, y + 4,
                        paint=ft.Paint(
                            color=ft.Colors.WHITE, stroke_width=2
                        ),
                    )
                )
                shapes.append(
                    cv.Line(
                        x - 4, y + 4, x + 4, y - 4,
                        paint=ft.Paint(
                            color=ft.Colors.WHITE, stroke_width=2
                        ),
                    )
                )
            label = (
                "↑" + _amount_text(v) if truncated else _amount_text(v)
            )
            shapes.append(
                cv.Text(
                    x, y - 14, label,
                    style=ft.TextStyle(
                        size=8, color=color, weight=ft.FontWeight.W_600
                    ),
                    alignment=ft.Alignment.TOP_CENTER,
                )
            )

    income_values = [float(v) for v in data["income"]]
    expense_values = [float(v) for v in data["expense"]]
    add_series(income_values, INCOME_COLOR)
    add_series(expense_values, EXPENSE_COLOR)

    for i, key in enumerate(data["key"]):
        shapes.append(
            cv.Text(
                point_x(i), plot_bottom + 3, str(key),
                style=ft.TextStyle(size=9, color=MUTED_COLOR),
                alignment=ft.Alignment.TOP_CENTER,
            )
        )

    canvas = cv.Canvas(shapes=shapes, width=canvas_w, height=CHART_HEIGHT)

    y_axis = ft.Column(
        [
            ft.Text(_axis_label(value, step), size=9, color=MUTED_COLOR)
            for value in ticks
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        height=plot_h,
        horizontal_alignment=ft.CrossAxisAlignment.END,
    )
    y_axis_wrap = ft.Column(
        [
            ft.Container(height=plot_top),
            y_axis,
            ft.Container(height=KEY_SPACE),
        ],
        spacing=0,
    )
    vline = ft.Column(
        [
            ft.Container(height=plot_top),
            ft.Container(width=1, height=plot_h, bgcolor=LINE_COLOR),
            ft.Container(height=KEY_SPACE),
        ],
        spacing=0,
    )

    plot = ft.Row(
        [
            y_axis_wrap,
            vline,
            ft.Container(
                content=ft.Row([canvas], scroll=ft.ScrollMode.AUTO),
                expand=True,
            ),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    return ft.Column([_legend(), plot], spacing=8)


def _distribution(
    bills: pd.DataFrame, dim: str, direction: str = "收入"
) -> list[tuple[str, float]]:
    """按维度返回指定收支方向(收入/支出)的分布 [(标签, 金额)]，仅保留正值。"""
    if bills is None or bills.empty:
        return []
    subset = bills[bills["income_expense"] == direction].copy()
    if subset.empty:
        return []
    subset["amount"] = pd.to_numeric(
        subset["amount"], errors="coerce"
    ).fillna(0.0)

    if dim == "时间":
        months = pd.to_numeric(
            subset["trade_time"].astype(str).str.slice(5, 7), errors="coerce"
        )
        subset = subset.assign(_month=months).dropna(subset=["_month"])
        grouped = (
            subset.groupby(subset["_month"].astype(int))["amount"]
            .sum()
            .sort_index()
        )
        return [
            (f"{int(month)}月", float(value))
            for month, value in grouped.items()
            if value > 0
        ]

    key = "category" if dim == "分类" else "platform"
    grouped = subset.groupby(key)["amount"].sum().sort_values(ascending=False)
    return [
        (str(name) if str(name) not in ("", "nan") else "未分类", float(value))
        for name, value in grouped.items()
        if value > 0
    ]


def _pie_angles(
    values: list[float], min_deg: float = MIN_PIE_DEG
) -> list[float]:
    """把各扇区数值换算成弧度，并对极小扇区做最小可见角度保底。

    返回角度之和严格为 2π，保证饼图完整无缝隙。
    """
    total = sum(values) or 1.0
    fractions = [value / total for value in values]
    n = len(fractions)
    min_frac = min_deg / 360.0
    small = [i for i, frac in enumerate(fractions) if frac < min_frac]
    if small and len(small) < n:
        deficit = sum(min_frac - fractions[i] for i in small)
        big_sum = sum(
            fractions[i] for i in range(n) if i not in small
        ) or 1.0
        adjusted: list[float] = []
        for i, frac in enumerate(fractions):
            if i in small:
                adjusted.append(min_frac)
            else:
                adjusted.append(frac - deficit * (frac / big_sum))
        scale = sum(adjusted) or 1.0
        fractions = [item / scale for item in adjusted]
    return [frac * 2 * math.pi for frac in fractions]


def _pie_canvas(items: list[tuple[str, float]], size: float = 160) -> ft.Control:
    radius = size / 2 - 4
    center = size / 2
    if len(items) == 1:
        return cv.Canvas(
            shapes=[
                cv.Circle(
                    center, center, radius=radius,
                    paint=ft.Paint(
                        color=PIE_COLORS[0], style=ft.PaintingStyle.FILL
                    ),
                )
            ],
            width=size,
            height=size,
        )

    values = [value for _, value in items]
    angles = _pie_angles(values)
    shapes: list[cv.Shape] = []
    start = -math.pi / 2  # 从正上方(12点)开始，顺时针绘制
    for index, angle in enumerate(angles):
        color = PIE_COLORS[index % len(PIE_COLORS)]
        shapes.append(
            cv.Arc(
                center - radius, center - radius, radius * 2, radius * 2,
                start_angle=start, sweep_angle=angle, use_center=True,
                paint=ft.Paint(color=color, style=ft.PaintingStyle.FILL),
            )
        )
        start += angle
    return cv.Canvas(shapes=shapes, width=size, height=size)


def _pie_legend(items: list[tuple[str, float]]) -> ft.Control:
    total = sum(value for _, value in items) or 1.0
    rows: list[ft.Control] = []
    for index, (label, value) in enumerate(items):
        color = PIE_COLORS[index % len(PIE_COLORS)]
        percent = value / total * 100
        rows.append(
            ft.Row(
                [
                    ft.Container(
                        width=10, height=10, bgcolor=color, border_radius=2
                    ),
                    ft.Container(
                        content=ft.Text(
                            label, size=11, color=TEXT_PRIMARY
                        ),
                        expand=True,
                    ),
                    ft.Text(format_money(value), size=11, color=MUTED_COLOR),
                    ft.Text(
                        f"{percent:.2f}%",
                        size=11,
                        color=color,
                        weight=ft.FontWeight.W_600,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
    return ft.Column(rows, spacing=8)


def build_pie_chart(
    bills: pd.DataFrame, dim: str, direction: str = "收入"
) -> ft.Control:
    items = _distribution(bills, dim, direction)
    if not items:
        return empty_state(f"暂无{direction}数据", icon=ft.Icons.PIE_CHART)
    return ft.Row(
        [
            _pie_canvas(items),
            ft.Container(content=_pie_legend(items), expand=True),
        ],
        spacing=16,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _pie_section(
    bills: pd.DataFrame, page: ft.Page, direction: str
) -> tuple[ft.Control, ft.Control]:
    """构建一个带 时间/分类/平台 切换的扇形图区块，返回 (标题行, 图表容器)。"""
    state = {"value": "时间"}
    holder = ft.Container(
        padding=12,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
    )
    tab_texts: dict[str, ft.Text] = {}

    def update_tabs() -> None:
        for value, text in tab_texts.items():
            selected = value == state["value"]
            text.color = ACCENT_COLOR if selected else MUTED_COLOR
            text.weight = (
                ft.FontWeight.W_600 if selected else ft.FontWeight.NORMAL
            )

    def set_dim(value: str) -> None:
        state["value"] = value
        holder.content = build_pie_chart(bills, value, direction)
        update_tabs()
        page.update()

    tabs: list[ft.Control] = []
    for value in PIE_DIMENSIONS:
        text = ft.Text(value, size=13, color=MUTED_COLOR)
        tab_texts[value] = text
        tabs.append(
            ft.Container(
                padding=ft.Padding(left=14, top=6, right=14, bottom=6),
                on_click=lambda e, v=value: set_dim(v),
                content=text,
            )
        )

    holder.content = build_pie_chart(bills, "时间", direction)
    update_tabs()
    header = ft.Row(
        [
            section_title(f"{direction}扇形图"),
            ft.Container(expand=True),
            ft.Row(tabs, spacing=8),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    return header, holder


def build(page: ft.Page, state: AppState) -> ft.Control:
    bills = load_bills(state.db_path)
    summary = summarize(bills)


    group_state = {"value": "月"}
    chart_holder = ft.Container(
        padding=12,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
    )
    line_holder = ft.Container(
        padding=12,
        border_radius=RADIUS_CARD,
        bgcolor=SURFACE,
        shadow=SHADOW_SOFT,
    )
    tab_texts: dict[str, ft.Text] = {}


    def update_tabs() -> None:
        for value, text in tab_texts.items():
            selected = value == group_state["value"]
            text.color = ACCENT_COLOR if selected else MUTED_COLOR
            text.weight = (
                ft.FontWeight.W_600 if selected else ft.FontWeight.NORMAL
            )

    def set_group(value: str) -> None:
        group_state["value"] = value
        chart_holder.content = build_histogram(bills, value)
        line_holder.content = build_line_chart(bills, value)
        update_tabs()
        page.update()


    tabs: list[ft.Control] = []
    for value in TIME_GROUPS:
        text = ft.Text(value, size=13, color=MUTED_COLOR)
        tab_texts[value] = text
        tabs.append(
            ft.Container(
                padding=ft.Padding(left=14, top=6, right=14, bottom=6),
                on_click=lambda e, v=value: set_group(v),
                content=text,
            )
        )

    chart_holder.content = build_histogram(bills, "月")
    line_holder.content = build_line_chart(bills, "月")
    update_tabs()
    tab_row = ft.Row(tabs, spacing=8)

    income_pie_header, income_pie_holder = _pie_section(bills, page, "收入")
    expense_pie_header, expense_pie_holder = _pie_section(bills, page, "支出")

    header_controls: list[ft.Control] = []
    if _page_width(page) >= 900:
        header_controls.append(
            page_title("统计", "收支直方图、折线图与收支扇形图")
        )

    return ft.Column(
        [
            *header_controls,
            ft.ResponsiveRow(
                [
                    metric_card(
                        "总收入", format_money(summary["income"]),
                        ft.Icons.TRENDING_UP, INCOME_COLOR,
                    ),
                    metric_card(
                        "总支出", format_money(summary["expense"]),
                        ft.Icons.TRENDING_DOWN, EXPENSE_COLOR,
                    ),
                    metric_card(
                        "净额", format_money(summary["net"]),
                        ft.Icons.ACCOUNT_BALANCE_WALLET, ACCENT_COLOR,
                    ),
                    metric_card(
                        "笔数", str(summary["count"]),
                        ft.Icons.RECEIPT_LONG, PRIMARY,
                    ),
                ],
                spacing=12,
                run_spacing=12,
            ),
            ft.Row(
                [
                    section_title("收支直方图"),
                    ft.Container(expand=True),
                    tab_row,
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            chart_holder,
            section_title("收支折线图"),
            line_holder,
            income_pie_header,
            income_pie_holder,
            expense_pie_header,
            expense_pie_holder,
        ],
        scroll=ft.ScrollMode.ADAPTIVE,
        expand=True,
        spacing=14,
    )

