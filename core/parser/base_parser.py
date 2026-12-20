from __future__ import annotations

import csv
import io
import logging
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import chardet
import pandas as pd

from utils.exceptions import BillParseError

logger = logging.getLogger(__name__)


class BaseBillParser(ABC):
    """账单解析器抽象基类。

    子类负责表头定位、数据区截取与业务清洗；
    文件读取、编码识别、金额/文本清洗由基类统一实现。
    """

    PLATFORM_LABEL: str = "账单"
    EMPTY_PLACEHOLDERS: set[str] = {"", "/", "nan", "None", "-", "NaN"}

    def parse(self, file_path: str | Path) -> pd.DataFrame:
        """对外主入口：读取文件并返回标准化后的账单 DataFrame。"""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"账单文件不存在：{path.resolve()}")
        if not path.is_file():
            raise BillParseError(f"给定路径不是文件：{path.resolve()}")

        try:
            raw = self._load_raw(path)
            header_index = self._locate_header(raw)
            table = self._extract_table(raw, header_index)
            cleaned = self._clean(table)
        except BillParseError:
            raise
        except Exception as exc:
            raise BillParseError(
                f"解析{self.PLATFORM_LABEL}账单失败：{type(exc).__name__}: {exc}"
            ) from exc

        if cleaned.empty:
            logger.warning("解析结果为空：文件可能不含有效交易记录")
        return cleaned

    @staticmethod
    def _detect_encoding(raw_bytes: bytes) -> str:
        """优先 BOM / UTF-8，GB 系列统一映射为 GB18030。"""
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig"
        try:
            raw_bytes.decode("utf-8")
            return "utf-8"
        except UnicodeDecodeError:
            pass

        detected = (chardet.detect(raw_bytes) or {}).get("encoding") or "gb18030"
        encoding = detected.lower()
        if encoding.startswith("gb"):
            return "gb18030"
        if encoding in ("ascii", "utf-8", "utf8"):
            return "utf-8"
        return detected

    def _load_raw(self, path: Path) -> pd.DataFrame:
        """读取为无表头原始 DataFrame。

        使用标准库 csv 解析并按最大列数补齐短行，避免 pandas 以首行
        列数为基准推断列宽时丢弃列数不一致的记录行。
        仅支持 .csv 与 .xlsx；旧版 .xls 需用户另存为 .xlsx。
        """
        suffix = path.suffix.lower()
        if suffix == ".xlsx":
            return pd.read_excel(path, header=None, dtype=str).fillna("")
        if suffix != ".csv":
            raise BillParseError(
                f"不支持的文件格式：{suffix or '（无扩展名）'}，仅支持 .csv / .xlsx"
            )

        raw_bytes = path.read_bytes()
        encoding = self._detect_encoding(raw_bytes)
        logger.info("[读取] 编码=%s", encoding)
        try:
            text = raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            text = raw_bytes.decode("gb18030")

        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            raise BillParseError("文件内容为空")

        max_cols = max(len(row) for row in rows)
        for row in rows:
            if len(row) < max_cols:
                row.extend([""] * (max_cols - len(row)))

        return pd.DataFrame(rows, dtype=str).fillna("")

    @abstractmethod
    def _locate_header(self, raw: pd.DataFrame) -> int:
        """返回表头所在行号（0-based）。"""

    @abstractmethod
    def _extract_table(self, raw: pd.DataFrame, header_index: int) -> pd.DataFrame:
        """从原始表截取数据区并按标准字段重命名。"""

    @abstractmethod
    def _clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """把原始表格清洗为统一输出列。"""

    @classmethod
    def _clean_amount(cls, value: Any) -> float | None:
        """清洗金额：去除 ¥ / ￥ / 逗号 / 空格，保留两位小数。"""
        if value is None:
            return None
        text = str(value).strip()
        if text in cls.EMPTY_PLACEHOLDERS:
            return None
        text = (
            text.replace("¥", "").replace("￥", "")
            .replace(",", "").replace(" ", "")
        )
        try:
            return round(float(text), 2)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _clean_text(cls, value: Any) -> str:
        """文本空值统一为空字符串。"""
        text = "" if value is None else str(value).strip()
        return "" if text in cls.EMPTY_PLACEHOLDERS else text