from __future__ import annotations

import pandas as pd

from core.parser.base_parser import BaseBillParser
from utils.exceptions import BillParseError


class WeChatBillParser(BaseBillParser):
    """微信支付账单解析器。

    接收微信官方导出的账单文件（CSV/XLSX），自动识别编码、定位表头、
    清洗无效记录，输出与数据库表一一对应的 pandas.DataFrame。

    退款口径：只过滤"交易关闭"。"已全额退款"的支出会伴随一条等额退款
    收入记录，两者保留后净额自动抵消；若删除支出而保留退款收入，
    反而会使净收入虚增。
    """

    PLATFORM_LABEL = "微信"

    HEADER_FIELDS: list[str] = [
        "交易时间", "交易类型", "交易对方", "商品", "收/支", "金额(元)",
        "支付方式", "当前状态", "交易单号", "商户单号", "备注",
    ]

    OUTPUT_COLUMNS: list[str] = [
        "transaction_id", "trade_time", "trade_type", "counterparty",
        "counterparty_account", "goods_description", "income_expense",
        "amount", "payment_method", "trade_status", "merchant_id",
        "remark", "platform",
    ]

    HEADER_KEYS: tuple[str, str] = ("交易时间", "交易单号")
    INVALID_STATUS_KEYWORD = "交易关闭"
    VALID_INCOME_EXPENSE = {"收入", "支出"}
    EMPTY_PLACEHOLDERS = {"", "/", "nan", "None", "-"}

    def _locate_header(self, raw: pd.DataFrame) -> int:
        for idx in range(min(len(raw), 200)):
            cells = {str(v).strip() for v in raw.iloc[idx].tolist()}
            if all(key in cells for key in self.HEADER_KEYS):
                return idx
        raise BillParseError(
            "未能定位到微信账单表头（需同时包含「交易时间」与「交易单号」），"
            "请确认文件是否为微信支付官方导出的账单。"
        )

    def _extract_table(self, raw: pd.DataFrame, header_index: int) -> pd.DataFrame:
        header_cells = [str(v).strip() for v in raw.iloc[header_index].tolist()]
        n_cols = len(header_cells)
        data = raw.iloc[header_index + 1:, :n_cols].copy()
        data.columns = header_cells

        for field in self.HEADER_FIELDS:
            if field not in data.columns:
                data[field] = ""
        return data[self.HEADER_FIELDS]

    def _clean(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in df.columns:
            df[col] = df[col].astype(str).str.strip()
        df = df[df.apply(lambda row: "".join(row.values).strip() != "", axis=1)]

        df = self._filter_by_datetime(df)
        df = df[~df["当前状态"].str.contains(self.INVALID_STATUS_KEYWORD, na=False)]

        df["amount"] = df["金额(元)"].map(self._clean_amount)
        df = df[df["amount"].notna()]
        df = df[df["收/支"].isin(self.VALID_INCOME_EXPENSE)]

        df["交易单号"] = df["交易单号"].astype(str).str.strip()
        df["商户单号"] = df["商户单号"].astype(str).str.strip()
        df = df[df["交易单号"].str.len() > 0]

        return pd.DataFrame({
            "transaction_id": df["交易单号"],
            "trade_time": df["交易时间"].dt.strftime("%Y-%m-%d %H:%M:%S"),
            "trade_type": df["交易类型"],
            "counterparty": df["交易对方"],
            "counterparty_account": "",
            "goods_description": df["商品"],
            "income_expense": df["收/支"],
            "amount": df["amount"].round(2),
            "payment_method": df["支付方式"],
            "trade_status": df["当前状态"],
            "merchant_id": df["商户单号"],
            "remark": df["备注"].map(self._clean_text),
            "platform": "微信",
        }).reset_index(drop=True)

    def _filter_by_datetime(self, df: pd.DataFrame) -> pd.DataFrame:
        series = df["交易时间"]
        parsed = pd.to_datetime(series, format="%Y-%m-%d %H:%M:%S", errors="coerce")
        if parsed.isna().any():
            fallback = pd.to_datetime(series, errors="coerce", format="mixed")
            parsed = parsed.fillna(fallback)
        df = df.copy()
        df["交易时间"] = parsed
        return df[df["交易时间"].notna()]