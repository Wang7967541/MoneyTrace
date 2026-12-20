"""账单问答(RAG)评测脚本。

用法：
    python scripts/eval_rag.py            # 检索召回(离线) + 问答准确率(需已配置模型)
    python scripts/eval_rag.py --no-llm   # 仅离线评测检索召回，不调用模型、不消耗 token
    python scripts/eval_rag.py --limit 3  # 只跑前 3 条问答用例

评测思路：
- 期望值全部由**数据库现算**（不是手写数字），避免评测本身出错；
- 问答用例：调用 ask_bills，判断回答中是否出现期望数字（容忍千分位/“万”/四舍五入）；
- 检索用例：调用 rank_bills，计算 Top-K 中命中期望分类的比例（recall@k）。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

try:  # Windows 控制台中文输出
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

import pandas as pd  # noqa: E402

from core.ai.retriever import rank_bills  # noqa: E402
from database.db_manager import DBManager, DEFAULT_DB_PATH  # noqa: E402
from service.ai_service import (  # noqa: E402
    _parse_time_range,
    ask_bills,
    get_ai_status,
)

# (问题, 方向, 分类可选)
SUM_CASES: list[tuple[str, str, str | None]] = [
    ("本月支出合计是多少？", "支出", None),
    ("本月收入合计是多少？", "收入", None),
    ("本月餐饮美食支出合计是多少？", "支出", "餐饮美食"),
    ("全部账单的总支出是多少？", "支出", None),
    ("上个月支出合计是多少？", "支出", None),
]

# 检索召回用例：(问题, 期望分类)
RECALL_CASES: list[tuple[str, str]] = [
    ("本月餐饮美食有哪些具体消费？", "餐饮美食"),
    ("这个月的交通出行花了哪些？", "交通出行"),
    ("本月有哪些购物消费记录？", "购物消费"),
]


def load_bills(db_path: str) -> pd.DataFrame:
    with DBManager(db_path) as db:
        db.init_table()
        return db.query_bills()


def _range_df(bills: pd.DataFrame, question: str) -> tuple[pd.DataFrame, str]:
    start, end, label = _parse_time_range(question)
    times = bills["trade_time"].astype(str)
    if start is None and end is None:
        return bills, label
    mask = pd.Series(True, index=bills.index)
    if start:
        mask &= times >= start
    if end:
        mask &= times <= end
    return bills[mask], label


def _expected_sum(
    bills: pd.DataFrame, question: str, direction: str, category: str | None
) -> tuple[float, int, str]:
    scoped, label = _range_df(bills, question)
    if category:
        scoped = scoped[scoped["category"] == category]
    amounts = pd.to_numeric(scoped["amount"], errors="coerce").fillna(0.0)
    chosen = scoped[scoped["income_expense"] == direction]
    values = pd.to_numeric(chosen["amount"], errors="coerce").fillna(0.0)
    return float(values.sum()), len(chosen), label


def _numbers(text: str) -> list[float]:
    """从回答中提取数字，遇到“万”自动 ×10000。"""
    results: list[float] = []
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*(万)?", text):
        value = float(match.group(1))
        if match.group(2):
            value *= 10000
        results.append(value)
    return results


def _contains_value(answer: str, expected: float) -> bool:
    if expected == 0:
        return any(abs(n) < 1e-6 for n in _numbers(answer))
    for n in _numbers(answer):
        if abs(n - expected) / max(abs(expected), 1.0) < 0.01:
            return True
    return False


def eval_retrieval(db_path: str, k: int = 8) -> None:
    bills = load_bills(db_path)
    print("\n== 检索召回评测（离线，不调用模型） ==")
    if bills.empty:
        print("无账单数据，跳过。")
        return

    for question, expect_category in RECALL_CASES:
        scoped, label = _range_df(bills, question)
        if scoped.empty:
            print(f"[SKIP] {question}（{label} 无数据）")
            continue
        available = int((scoped["category"] == expect_category).sum())
        if available == 0:
            print(
                f"[SKIP] {question}（{label} 内无「{expect_category}」记录）"
            )
            continue
        top = rank_bills(scoped, question, k=k)
        if top.empty:
            print(f"[FAIL] {question}（未召回任何明细）")
            continue
        hits = int((top["category"] == expect_category).sum())
        recall = hits / len(top)
        mark = "PASS" if recall >= 0.5 else "FAIL"
        print(
            f"[{mark}] {question} | 期望分类={expect_category}"
            f" | recall@{k}={recall:.0%}（{hits}/{len(top)}）"
        )


def eval_llm(db_path: str, limit: int | None = None) -> None:
    status = get_ai_status()
    print("\n== 问答准确率评测 ==")
    if not status["configured"]:
        print("未配置 AI_API_KEY，跳过问答评测（可用 --no-llm 只跑检索）。")
        return

    bills = load_bills(db_path)
    if bills.empty:
        print("无账单数据，跳过。")
        return

    cases = SUM_CASES[:limit] if limit else SUM_CASES
    passed = 0
    total_tokens = 0
    latencies: list[float] = []

    for question, direction, category in cases:
        expected, count, label = _expected_sum(
            bills, question, direction, category
        )
        if count == 0:
            print(f"[SKIP] {question}（{label} 无数据）")
            continue

        start = time.perf_counter()
        try:
            result = ask_bills(question, db_path=db_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] {question} | {type(exc).__name__}: {exc}")
            continue
        latency = time.perf_counter() - start
        latencies.append(latency)
        total_tokens += result.total_tokens

        ok = _contains_value(result.answer, expected)
        passed += 1 if ok else 0
        mark = "PASS" if ok else "FAIL"
        print(
            f"[{mark}] {question} | 期望≈{expected:,.2f}（{count} 笔）"
            f" | {latency:.2f}s | {result.total_tokens} tok"
        )
        if not ok:
            snippet = result.answer.replace("\n", " ")[:120]
            print(f"        回答片段：{snippet}")

    scored = len(latencies)
    accuracy = passed / scored if scored else 0.0
    avg_latency = sum(latencies) / scored if scored else 0.0
    print(
        f"\n汇总：通过 {passed}/{scored}（准确率 {accuracy:.0%}）"
        f" | 平均延迟 {avg_latency:.2f}s | 总消耗 {total_tokens} tokens"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="账单问答(RAG)评测")
    parser.add_argument("--no-llm", action="store_true", help="只跑检索评测")
    parser.add_argument("--limit", type=int, default=None, help="问答用例条数上限")
    parser.add_argument("--k", type=int, default=8, help="检索 Top-K")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="数据库路径")
    args = parser.parse_args()

    print(f"数据库：{args.db}")
    eval_retrieval(args.db, k=args.k)
    if not args.no_llm:
        eval_llm(args.db, limit=args.limit)


if __name__ == "__main__":
    main()