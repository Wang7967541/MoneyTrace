from __future__ import annotations

import math
import re

import pandas as pd

# 参与检索的账单文本字段（不含交易单号等敏感字段）
_DOC_FIELDS = (
    "counterparty",
    "goods_description",
    "category",
    "platform",
    "income_expense",
    "remark",
)


def _tokens(text: str) -> list[str]:
    """切词：英文/数字按词，中文按字符 2-gram（适配中英混排的账单短文本）。"""
    text = (text or "").lower()
    tokens = re.findall(r"[a-z0-9]+", text)
    han = re.sub(r"[^\u4e00-\u9fff]", "", text)
    if len(han) == 1:
        tokens.append(han)
    for i in range(len(han) - 1):
        tokens.append(han[i:i + 2])
    return tokens


def _doc_text(row) -> str:
    parts: list[str] = []
    for key in _DOC_FIELDS:
        value = row.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text and text.lower() != "nan":
            parts.append(text)
    return " ".join(parts)


def _term_freq(tokens: list[str]) -> dict[str, int]:
    tf: dict[str, int] = {}
    for tok in tokens:
        tf[tok] = tf.get(tok, 0) + 1
    return tf


def rank_bills(df: pd.DataFrame, query: str, k: int = 8) -> pd.DataFrame:
    """轻量词法向量检索：字符 n-gram TF-IDF + 余弦相似度，返回最相关的 k 条账单。

    - 纯本地计算，不依赖向量库或模型，零额外依赖；
    - 仅在同一时间范围的账单里召回"相关明细"，不改变聚合统计（金额仍由数据库算）。
    """
    if df is None or df.empty:
        return df if df is not None else pd.DataFrame()

    docs = [_term_freq(_tokens(_doc_text(row))) for _, row in df.iterrows()]
    q_tf = _term_freq(_tokens(query))
    if not q_tf:
        return df.iloc[0:0]

    n_docs = len(docs)
    doc_freq: dict[str, int] = {}
    for tf in docs:
        for term in tf:
            doc_freq[term] = doc_freq.get(term, 0) + 1

    def _weigh(tf: dict[str, int]) -> dict[str, float]:
        return {
            term: (1 + math.log(count))
            * (math.log((n_docs + 1) / (doc_freq.get(term, 0) + 1)) + 1)
            for term, count in tf.items()
        }

    q_vec = _weigh(q_tf)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values()))

    scores: list[float] = []
    for tf in docs:
        d_vec = _weigh(tf)
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values()))
        scores.append(dot / (q_norm * d_norm) if q_norm and d_norm else 0.0)

    order = sorted(range(n_docs), key=lambda i: scores[i], reverse=True)[:k]
    order = [i for i in order if scores[i] > 0]
    return df.iloc[order]


def format_related(df: pd.DataFrame, include_merchant: bool = True) -> str:
    """把检索到的账单渲染成脱敏文本：不含单号与备注，时间只保留到日。"""
    lines: list[str] = []
    for _, row in df.iterrows():
        day = str(row.get("trade_time", ""))[:10]
        amount = float(row.get("amount", 0) or 0)
        parts = [day, str(row.get("platform", "")), str(row.get("category", ""))]
        if include_merchant:
            counterparty = str(row.get("counterparty", "") or "").strip()
            if counterparty and counterparty.lower() != "nan":
                parts.append(counterparty)
        direction = str(row.get("income_expense", "") or "").strip()
        parts.append(f"{direction} {amount:.2f}")
        lines.append("、".join(p for p in parts if p))
    return "\n".join(f"- {line}" for line in lines)