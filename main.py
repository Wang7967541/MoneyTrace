# -*- coding: utf-8 -*-
"""
钱循迹 - 账单导入命令行入口

用法示例:
    # 导入微信账单（默认平台）
    python main.py "./微信支付账单流水文件.xlsx"

    # 导入支付宝账单
    python main.py "./支付宝账单.csv" --platform alipay

    # 指定数据库路径
    python main.py "./微信支付账单流水文件.xlsx" --db ./data/custom.db

退出码约定:
    0  成功
    1  文件不存在
    2  解析失败 (BillParseError) / 命令行参数错误 (argparse 或 ValueError)
    3  数据库错误 (DBError)
"""

# sys 用于与解释器交互：读取 stderr、设置退出码
import sys
# argparse 用于解析命令行参数
import argparse

from service.bill_service import PARSER_REGISTRY, import_bill
from utils.exceptions import BillParseError, DBError


def build_arg_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器（单独抽出来便于单元测试）。"""
    arg_parser = argparse.ArgumentParser(
        description="钱循迹 - 账单导入工具（支持微信 / 支付宝）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    arg_parser.add_argument(
        "file",
        help="账单文件路径（.csv / .xlsx），微信、支付宝官方导出均可",
    )
    arg_parser.add_argument(
        "--platform",
        default="wechat",
        choices=sorted(PARSER_REGISTRY),
        help="账单平台，默认 wechat",
    )
    arg_parser.add_argument(
        "--db",
        default="./data/money_tracker.db",
        help="数据库路径，默认 ./data/money_tracker.db",
    )
    return arg_parser


def main() -> None:
    """程序主入口：解析参数 → 导入账单 → 打印统计结果。"""
    arg_parser = build_arg_parser()
    args = arg_parser.parse_args()

    try:
        # ⚠️ 关键修复：用关键字参数传入 db_path，
        # 否则第二个位置参数会被当成 platform，导致 ValueError
        stats = import_bill(
            args.file,
            platform=args.platform,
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
        # argparse 的 choices 会先拦截非法 platform；这里兜底其它参数错误
        print(f"[参数错误] {exc}", file=sys.stderr)
        sys.exit(2)

    # 打印最终统计
    print("-" * 40)
    print(f"成功导入：{stats['inserted']} 条")
    print(f"重复跳过：{stats['duplicated']} 条")
    print(f"无效跳过：{stats['skipped']} 条")
    print("-" * 40)


# 只有直接 `python main.py` 运行才执行 main()；
# 被 import 时（例如单元测试）不会触发
if __name__ == "__main__":
    main()