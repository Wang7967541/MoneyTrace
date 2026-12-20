# -*- coding: utf-8 -*-
"""
钱循迹 - 账单导入与统计命令行入口

用法示例:
    # 导入微信账单（默认平台）
    python main.py "./微信支付账单流水文件.xlsx"

    # 导入支付宝账单
    python main.py "./支付宝账单.csv" --platform alipay

    # 指定数据库路径
    python main.py "./微信支付账单流水文件.xlsx" --db ./data/custom.db

    # 输出统计报表（可选按日期 / 平台筛选）
    python main.py --report
    python main.py --report --start 2026-09-01 --end 2026-10-31 --platform wechat

    # 为历史账单补充分类标签（--reclassify 重算全部）
    python main.py --classify
    python main.py --reclassify

    # 调用模型生成消费分析（需在 .env 配置 AI_API_KEY）
    python main.py --ai
    python main.py --ai --start 2026-09-01 --end 2026-10-31

    # 备份数据库 / 导出账单
    python main.py --backup
    python main.py --export xlsx
    python main.py --export csv --start 2026-09-01 --end 2026-10-31

退出码约定:
    0  成功
    1  文件不存在
    2  解析失败 (BillParseError) / 命令行参数错误 (argparse 或 ValueError)
    3  数据库错误 (DBError) / 备份或导出失败
    4  AI 配置或请求错误 (AIError)
"""

import argparse
import sys
import unicodedata
from pathlib import Path

import pandas as pd

from core.classifier.rule_classifier import classify_database
from core.classifier.stats_calculator import expense_by_category
from database.db_manager import DBManager, DEFAULT_DB_PATH
from service.ai_service import analyze_bills
from service.bill_service import PLATFORM_LABEL, PARSER_REGISTRY, import_bill
from service.stats_service import monthly_summary, platform_summary, summarize
from utils.exceptions import AIError, BillParseError, DBError
from utils.exporter import backup_database, export_bills_csv, export_bills_excel


def build_arg_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器（单独抽出来便于单元测试）。"""
    arg_parser = argparse.ArgumentParser(
        description="钱循迹 - 账单导入与统计工具（支持微信 / 支付宝）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    arg_parser.add_argument(
        "file",
        nargs="?",
        help="账单文件路径（.csv / .xlsx）；使用 --report 时省略",
    )
    arg_parser.add_argument(
        "--platform",
        default=None,
        choices=sorted(PARSER_REGISTRY),
        help="导入时的账单平台（默认 wechat）；--report 时作为筛选条件（默认全部）",
    )
    arg_parser.add_argument(
        "--db",
        default=DEFAULT_DB_PATH,
        help=f"数据库路径，默认 {DEFAULT_DB_PATH}",
    )
    arg_parser.add_argument(
        "--backup",
        action="store_true",
        help="备份当前数据库到 data/backups/",
    )
    arg_parser.add_argument(
        "--export",
        choices=["csv", "xlsx"],
        default=None,
        help="导出账单为 CSV 或 Excel（可用 --start/--end/--platform 筛选）",
    )
    arg_parser.add_argument(
        "--classify",
        action="store_true",
        help="为尚未分类的账单补充分类标签",
    )
    arg_parser.add_argument(
        "--reclassify",
        action="store_true",
        help="重新计算全部分类标签",
    )
    arg_parser.add_argument(
        "--ai",
        action="store_true",
        help="调用模型生成账单分析（需配置 AI_API_KEY）",
    )
    arg_parser.add_argument(
        "--report",
        action="store_true",
        help="输出统计报表，不导入账单",
    )
    arg_parser.add_argument(
        "--start", default=None, help="报表起始日期，如 2026-09-01"
    )
    arg_parser.add_argument(
        "--end", default=None, help="报表结束日期，如 2026-10-31"
    )
    return arg_parser


def main() -> None:
    """程序主入口：报表模式或导入模式。"""
    from utils.logging_config import setup_logging

    setup_logging()
    arg_parser = build_arg_parser()
    args = arg_parser.parse_args()

    if args.backup:
        _run_backup(args.db)
        return

    if args.export:
        _run_export(args.db, args.export, args.start, args.end, args.platform)
        return

    if args.classify or args.reclassify:
        _run_classify(args.db, overwrite=args.reclassify)
        return

    if args.ai:
        _run_ai(args.db, args.start, args.end, args.platform)
        return

    if args.report:
        _run_report(args.db, args.start, args.end, args.platform)
        return

    if not args.file:
        print("[参数错误] 缺少账单文件路径（或使用 --report 查看报表）", file=sys.stderr)
        sys.exit(2)

    try:
        stats = import_bill(
            args.file,
            platform=args.platform or "wechat",
            db_path=args.db,
        )
    except FileNotFoundError as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        sys.exit(1)
    except BillParseError as exc:
        print(f"[解析失败] {exc}", file=sys.stderr)
        sys.exit(2)
    except DBError as exc:
        print(f"[数据库错误] {exc}", file=sys.stderr)
        sys.exit(3)
    except ValueError as exc:
        print(f"[参数错误] {exc}", file=sys.stderr)
        sys.exit(2)

    print("-" * 40)
    print(f"成功导入：{stats['inserted']} 条")
    print(f"重复跳过：{stats['duplicated']} 条")
    print(f"无效跳过：{stats['skipped']} 条")
    print("-" * 40)


def _run_backup(db_path: str) -> None:
    """备份当前数据库。"""
    try:
        target = backup_database(db_path)
    except (FileNotFoundError, OSError) as exc:
        print(f"[备份失败] {exc}", file=sys.stderr)
        sys.exit(3)

    print(f"备份完成：{target}")


def _run_export(
    db_path: str,
    fmt: str,
    start_date: str | None,
    end_date: str | None,
    platform: str | None,
) -> None:
    """按筛选条件导出账单为 CSV 或 Excel。"""
    platform_label = PLATFORM_LABEL.get(platform) if platform else None

    try:
        with DBManager(db_path) as db:
            db.init_table()
            bills = db.query_bills(
                start_date=start_date,
                end_date=end_date,
                platform=platform_label,
            )
    except DBError as exc:
        print(f"[数据库错误] {exc}", file=sys.stderr)
        sys.exit(3)

    if bills.empty:
        print("没有符合条件的账单记录。")
        return

    try:
        if fmt == "xlsx":
            target = export_bills_excel(bills)
        else:
            target = export_bills_csv(bills)
    except (OSError, ValueError, ImportError) as exc:
        print(f"[导出失败] {exc}", file=sys.stderr)
        sys.exit(3)

    print(f"导出完成：{target}（{len(bills)} 条）")


def _run_classify(db_path: str, overwrite: bool = False) -> None:
    """为库内账单补充分类标签。"""
    try:
        stats = classify_database(db_path, overwrite=overwrite)
    except DBError as exc:
        print(f"[数据库错误] {exc}", file=sys.stderr)
        sys.exit(3)

    action = "重新分类" if overwrite else "补充分类"
    print(f"{action}完成：更新 {stats['updated']} 条，跳过 {stats['skipped']} 条")


def _run_ai(
    db_path: str,
    start_date: str | None,
    end_date: str | None,
    platform: str | None,
) -> None:
    """调用模型生成账单分析。"""
    platform_label = PLATFORM_LABEL.get(platform) if platform else None

    try:
        analysis = analyze_bills(
            db_path,
            start_date=start_date,
            end_date=end_date,
            platform=platform_label,
        )
    except AIError as exc:
        print(f"[AI 错误] {exc}", file=sys.stderr)
        sys.exit(4)

    print("=" * 52)
    print("钱循迹 AI 分析")
    print("=" * 52)
    print(analysis.content)
    print()
    print(f"模型：{analysis.model} · {analysis.generated_at}")


def _run_report(
    db_path: str,
    start_date: str | None,
    end_date: str | None,
    platform: str | None,
) -> None:
    """查询数据库并输出文本报表。"""
    platform_label = PLATFORM_LABEL.get(platform) if platform else None

    try:
        with DBManager(db_path) as db:
            db.init_table()
            bills = db.query_bills(
                start_date=start_date,
                end_date=end_date,
                platform=platform_label,
            )
    except DBError as exc:
        print(f"[数据库错误] {exc}", file=sys.stderr)
        sys.exit(3)

    summary = summarize(bills)
    if summary["count"] == 0:
        print("没有符合条件的账单记录。")
        return

    print("=" * 52)
    print("钱循迹 账单报表")
    print("=" * 52)
    print(f"数据库：{Path(db_path).resolve()}")
    print(f"时间范围：{summary['start']} ~ {summary['end']}")
    if platform_label:
        print(f"平台筛选：{platform_label}")
    print()
    print(f"笔数：{summary['count']}")
    print(f"收入：{summary['income']:,.2f}")
    print(f"支出：{summary['expense']:,.2f}")
    print(f"净额：{summary['net']:,.2f}")

    print("\n按月汇总")
    print(_render_summary_table("月份", monthly_summary(bills), "month"))

    print("\n按平台汇总")
    print(_render_summary_table("平台", platform_summary(bills), "platform"))

    print("\n按分类汇总（支出）")
    print(_render_summary_table("分类", expense_by_category(bills), "category"))

    print("\n注：支出为账面毛支出，退款收入已计入收入，净额已相互抵消。")


def _render_summary_table(
    key_title: str, summary_df: pd.DataFrame, key_column: str
) -> str:
    """把按月 / 按平台汇总结果渲染成等宽文本表格。"""
    rows = [
        [
            str(row[key_column]),
            f"{row['income']:,.2f}",
            f"{row['expense']:,.2f}",
            f"{row['net']:,.2f}",
            str(row["count"]),
        ]
        for _, row in summary_df.iterrows()
    ]
    return _render_table(
        [key_title, "收入", "支出", "净额", "笔数"],
        rows,
        ["left", "right", "right", "right", "right"],
    )


def _render_table(
    headers: list[str], rows: list[list[str]], aligns: list[str]
) -> str:
    widths = [
        max([_display_width(headers[i])] + [_display_width(row[i]) for row in rows])
        for i in range(len(headers))
    ]
    lines = [
        "  ".join(_pad(h, widths[i], aligns[i]) for i, h in enumerate(headers)),
        "  ".join("-" * width for width in widths),
    ]
    for row in rows:
        lines.append(
            "  ".join(_pad(cell, widths[i], aligns[i]) for i, cell in enumerate(row))
        )
    return "\n".join(lines)


def _display_width(text: str) -> int:
    """按终端显示宽度计算，中文等全角字符占 2 列。"""
    return sum(
        2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        for ch in text
    )


def _pad(text: str, width: int, align: str) -> str:
    padding = max(0, width - _display_width(text))
    if align == "right":
        return " " * padding + text
    return text + " " * padding


if __name__ == "__main__":
    main()