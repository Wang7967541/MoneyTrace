from __future__ import annotations

import pandas as pd

from core.parser.base_parser import BaseBillParser
from utils.exceptions import BillParseError


class AliPayBillParser(BaseBillParser):
    """支付宝账单解析器（兼容 App 版 / 网页版导出格式）。

    - App 版表头：
        交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,
        交易状态,交易订单号,商家订单号,备注
    - 网页版表头：
        交易号,商家订单号,交易创建时间,付款时间,最近修改时间,交易来源地,类型,
        交易对方,商品名称,金额（元）,收/支,交易状态,服务费（元）,成功退款（元）,
        备注,资金状态
    自动识别：扫描前 200 行，命中哪组关键字走哪套清洗分支。

    退款口径：只过滤"交易关闭"。退款支出与退款收入成对出现，
    全部保留后净额才能相互抵消。
    """

    PLATFORM_LABEL = "支付宝"

    HEADER_FIELDS_APP: list[str] = [
        "交易时间", "交易分类", "交易对方", "对方账号", "商品说明",
        "收/支", "金额", "收/付款方式", "交易状态", "交易订单号",
        "商家订单号", "备注",
    ]

    HEADER_FIELDS_WEB: list[str] = [
        "交易号", "商家订单号", "交易创建时间", "付款时间", "最近修改时间",
        "交易来源地", "类型", "交易对方", "商品名称", "金额（元）",
        "收/支", "交易状态", "服务费（元）", "成功退款（元）", "备注", "资金状态",
    ]

    HEADER_KEY_GROUPS: list[tuple[str, tuple[str, ...]]] = [
        ("app", ("交易时间", "交易订单号")),
        ("web", ("交易号", "交易创建时间", "商家订单号")),
    ]

    OUTPUT_COLUMNS: list[str] = [
        "transaction_id", "trade_time", "trade_type", "counterparty",
        "counterparty_account", "goods_description", "income_expense",
        "amount", "payment_method", "trade_status", "merchant_id",
        "remark", "platform",
    ]

    INVALID_STATUS_KEYWORD = "交易关闭"
    VALID_INCOME_EXPENSE = {"收入", "支出"}
    EMPTY_PLACEHOLDERS = {"", "/", "nan", "None", "-", "NaN"}

    def __init__(self) -> None:
        self._format: str | None = None
        self._header_fields: list[str] = []

    def _locate_header(self, raw: pd.DataFrame) -> int:
        for idx in range(min(len(raw), 200)):
            cells = self._row_cells(raw, idx)
            for fmt, keys in self.HEADER_KEY_GROUPS:
                if all(k in cells for k in keys):
                    self._format = fmt
                    self._header_fields = (
                        self.HEADER_FIELDS_APP if fmt == "app"
                        else self.HEADER_FIELDS_WEB
                    )
                    print(f"[定位] 表头在第 {idx} 行（0-based），格式: {fmt} 版")
                    return idx

        all_known = set(self.HEADER_FIELDS_APP) | set(self.HEADER_FIELDS_WEB)
        best_idx, best_hits, best_cells = -1, 0, set()
        for idx in range(min(len(raw), 200)):
            cells = self._row_cells(raw, idx)
            hits = len(cells & all_known)
            if hits > best_hits:
                best_idx, best_hits, best_cells = idx, hits, cells

        if best_hits >= 8:
            if "交易时间" in best_cells and "交易订单号" in best_cells:
                self._format = "app"
                self._header_fields = self.HEADER_FIELDS_APP
            elif "交易号" in best_cells and "交易创建时间" in best_cells:
                self._format = "web"
                self._header_fields = self.HEADER_FIELDS_WEB
            else:
                self._format = "app"
                self._header_fields = self.HEADER_FIELDS_APP
            print(f"[定位] 表头在第 {best_idx} 行（模糊命中 {best_hits} 字段），"
                  f"格式: {self._format} 版")
            return best_idx

        preview = "\n".join(
            f"  行{i:02d}: {raw.iloc[i].tolist()[:8]}"
            for i in range(min(30, len(raw)))
        )
        raise BillParseError(
            "未能定位到支付宝账单表头。\n"
            f"最高匹配字段数 = {best_hits}（阈值 8）\n"
            f"文件前 30 行：\n{preview}"
        )

    @staticmethod
    def _row_cells(raw: pd.DataFrame, idx: int) -> set[str]:
        cells: set[str] = set()
        for v in raw.iloc[idx].tolist():
            s = str(v).strip().lstrip("\ufeff").strip()
            if s:
                cells.add(s)
        return cells

    def _extract_table(self, raw: pd.DataFrame, header_index: int) -> pd.DataFrame:
        header_cells = [
            str(v).strip().lstrip("\ufeff").strip()
            for v in raw.iloc[header_index].tolist()
        ]
        n_cols = len(header_cells)
        data = raw.iloc[header_index + 1:, :n_cols].copy()
        data.columns = header_cells

        for field in self._header_fields:
            if field not in data.columns:
                data[field] = ""
        return data[self._header_fields]

    def _clean(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in df.columns:
            df[col] = df[col].astype(str).str.strip()

        df = df[df.apply(lambda row: "".join(row.values).strip() != "", axis=1)]

        if self._format == "app":
            return self._clean_app(df)
        return self._clean_web(df)

    def _clean_app(self, df: pd.DataFrame) -> pd.DataFrame:
        df = self._filter_by_datetime(df, time_col="交易时间")
        df = df[~df["交易状态"].str.contains(self.INVALID_STATUS_KEYWORD, na=False)]
        df["amount"] = df["金额"].map(self._clean_amount)
        df = df[df["amount"].notna()]
        df = df[df["收/支"].isin(self.VALID_INCOME_EXPENSE)]
        df = df[df["交易订单号"].str.len() > 0]

        return pd.DataFrame({
            "transaction_id":       df["交易订单号"],
            "trade_time":           df["交易时间"].dt.strftime("%Y-%m-%d %H:%M:%S"),
            "trade_type":           df["交易分类"],
            "counterparty":         df["交易对方"],
            "counterparty_account": df["对方账号"],
            "goods_description":    df["商品说明"],
            "income_expense":       df["收/支"],
            "amount":               df["amount"].round(2),
            "payment_method":       df["收/付款方式"],
            "trade_status":         df["交易状态"],
            "merchant_id":          df["商家订单号"],
            "remark":               df["备注"].map(self._clean_text),
            "platform":             "支付宝",
        }).reset_index(drop=True)

    def _clean_web(self, df: pd.DataFrame) -> pd.DataFrame:
        df = self._filter_by_datetime(df, time_col="交易创建时间")
        df = df[~df["交易状态"].str.contains(self.INVALID_STATUS_KEYWORD, na=False)]
        df["amount"] = df["金额（元）"].map(self._clean_amount)
        df = df[df["amount"].notna()]
        df = df[df["收/支"].isin(self.VALID_INCOME_EXPENSE)]
        df = df[df["交易号"].str.len() > 0]

        return pd.DataFrame({
            "transaction_id":       df["交易号"],
            "trade_time":           df["交易创建时间"].dt.strftime("%Y-%m-%d %H:%M:%S"),
            "trade_type":           df["类型"],
            "counterparty":         df["交易对方"],
            "counterparty_account": "",
            "goods_description":    df["商品名称"],
            "income_expense":       df["收/支"],
            "amount":               df["amount"].round(2),
            "payment_method":       "",
            "trade_status":         df["交易状态"],
            "merchant_id":          df["商家订单号"],
            "remark":               df["备注"].map(self._clean_text),
            "platform":             "支付宝",
        }).reset_index(drop=True)

    def _filter_by_datetime(self, df: pd.DataFrame, time_col: str) -> pd.DataFrame:
        series = df[time_col]
        parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                    "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M"):
            mask = parsed.isna()
            if not mask.any():
                break
            try:
                parsed.loc[mask] = pd.to_datetime(
                    series[mask], format=fmt, errors="coerce"
                )
            except Exception:
                pass
        mask = parsed.isna()
        if mask.any():
            try:
                parsed.loc[mask] = pd.to_datetime(series[mask], errors="coerce")
            except Exception:
                pass
        df = df.copy()
        df[time_col] = parsed
        return df[df[time_col].notna()]