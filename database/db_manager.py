#所有类型注解都变成字符串延迟求值，允许在类里面直接写 `-> A`，不用写成字符串 `-> "A"`。
from __future__ import annotations
import sqlite3
import sys
from pathlib import Path
import pandas as pd

from utils.exceptions import DBError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = str(PROJECT_ROOT / "data" / "money_tracker.db")

# ============================================================
# bills 表结构唯一数据源
#   新增字段只改这里，DDL / COLUMNS / 迁移全部自动跟随
# ============================================================
BILL_SCHEMA: dict[str, str] = {
    "id":                   "INTEGER PRIMARY KEY AUTOINCREMENT",
    "transaction_id":       "TEXT UNIQUE NOT NULL",
    "trade_time":           "DATETIME NOT NULL",
    "trade_type":           "TEXT",
    "counterparty":         "TEXT",
    "counterparty_account": "TEXT",              # ← 新增：支付宝"对方账号"，微信填 ""
    "goods_description":    "TEXT",
    "income_expense":       "TEXT NOT NULL",
    "amount":               "REAL NOT NULL",
    "payment_method":       "TEXT",
    "trade_status":         "TEXT",
    "merchant_id":          "TEXT",
    "remark":               "TEXT",
    "category":             "TEXT",
    "platform":             "TEXT NOT NULL",
    "created_at":           "DATETIME DEFAULT CURRENT_TIMESTAMP",
}

# 业务字段（解析器输出 / 入库 / 查询用），排除 id 与 created_at
BILL_COLUMNS: list[str] = [k for k in BILL_SCHEMA if k not in ("id", "created_at")]

# ============================================================
# quick_drafts 速记草稿表：仅保存「记一笔」写入的账单
#   不参与 bills 的统计与资产计算
# ============================================================
DRAFT_SCHEMA: dict[str, str] = {
    "id":             "INTEGER PRIMARY KEY AUTOINCREMENT",
    "transaction_id": "TEXT UNIQUE NOT NULL",
    "trade_time":     "DATETIME NOT NULL",
    "income_expense": "TEXT NOT NULL",
    "amount":         "REAL NOT NULL",
    "category":       "TEXT",
    "platform":       "TEXT",
    "remark":         "TEXT",
    "created_at":     "DATETIME DEFAULT CURRENT_TIMESTAMP",
}
DRAFT_COLUMNS: list[str] = [
    k for k in DRAFT_SCHEMA if k not in ("id", "created_at")
]

# ALTER TABLE ADD COLUMN 不支持的关键字（命中即拒绝自动迁移，改人工处理）
_ALTER_FORBIDDEN = ("PRIMARY KEY", "UNIQUE", "NOT NULL", "CURRENT_TIMESTAMP")


class DBManager:
    """SQLite 数据库管理器。

    职责：
        - 建库建表
        - 表结构自动演进：init_table() 时对比 BILL_SCHEMA 与真实表结构，
          缺失的可空字段自动 ALTER TABLE ADD COLUMN
        - 批量去重入库
    """

    COLUMNS: list[str] = BILL_COLUMNS
    SCHEMA: dict[str, str] = BILL_SCHEMA
    DRAFT_COLUMNS: list[str] = DRAFT_COLUMNS
    DRAFT_SCHEMA: dict[str, str] = DRAFT_SCHEMA

    CREATE_INDEX_SQL = [
        "CREATE INDEX IF NOT EXISTS idx_bills_trade_time ON bills(trade_time);",
        "CREATE INDEX IF NOT EXISTS idx_bills_platform ON bills(platform);",
        "CREATE INDEX IF NOT EXISTS idx_bills_category ON bills(category);",
    ]

    CREATE_DRAFT_INDEX_SQL = [
        "CREATE INDEX IF NOT EXISTS idx_drafts_trade_time "
        "ON quick_drafts(trade_time);",
    ]

    _CHUNK_SIZE = 500

    # 入库前必须非空的字段；缺失或全空的行计入 skipped，不写库
    REQUIRED_COLUMNS: tuple[str, ...] = (
        "transaction_id", "trade_time", "income_expense", "amount", "platform",
    )
    _INVALID_TEXT_VALUES = {"", "nan", "none", "nat", "null"}

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        # INSERT SQL 依赖 COLUMNS，放实例属性避免类定义固化
        self._insert_sql = (
            f"INSERT INTO bills ({', '.join(self.COLUMNS)}) "
            f"VALUES ({', '.join(['?'] * len(self.COLUMNS))});"
        )

    # ---- 连接管理（不变） ----
    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            try:
                self._conn = sqlite3.connect(str(self.db_path))
                self._conn.execute("PRAGMA journal_mode=WAL;")
                self._conn.execute("PRAGMA foreign_keys=ON;")
            except sqlite3.Error as exc:
                raise DBError(f"连接数据库失败: {self.db_path} -> {exc}") from exc
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "DBManager":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    # ---- 建表 + 自动迁移（核心改动） ----
    def init_table(self) -> None:
        """初始化表结构，并自动补齐缺失字段。

        流程：
            1) CREATE TABLE IF NOT EXISTS（新库一次性建全）
            2) PRAGMA table_info 读出现有字段
            3) BILL_SCHEMA - 现有字段 = 待补字段
            4) 对可空普通字段执行 ALTER TABLE ADD COLUMN
            5) 老记录新字段 NULL 统一回填 ''（与解析层约定一致）
            6) 建索引（必须放在迁移之后，否则老库缺列会失败）
        """
        conn = self.connect()
        try:
            with conn:
                conn.execute(self._build_create_sql())
                conn.execute(self._build_draft_create_sql())
            self._migrate_schema(conn)
            with conn:
                for sql in self.CREATE_INDEX_SQL:
                    conn.execute(sql)
            with conn:
                for sql in self.CREATE_DRAFT_INDEX_SQL:
                    conn.execute(sql)
        except sqlite3.Error as exc:
            raise DBError(f"建表/迁移失败: {exc}") from exc

    @classmethod
    def _build_create_sql(cls) -> str:
        body = ",\n        ".join(f"{name} {ddl}" for name, ddl in cls.SCHEMA.items())
        return f"CREATE TABLE IF NOT EXISTS bills (\n        {body}\n    );"

    @classmethod
    def _build_draft_create_sql(cls) -> str:
        body = ",\n        ".join(
            f"{name} {ddl}" for name, ddl in cls.DRAFT_SCHEMA.items()
        )
        return (
            f"CREATE TABLE IF NOT EXISTS quick_drafts (\n        {body}\n    );"
        )

    @staticmethod
    def _existing_columns(conn: sqlite3.Connection) -> set[str]:
        return {row[1] for row in conn.execute("PRAGMA table_info(bills)")}

    def _migrate_schema(self, conn: sqlite3.Connection) -> None:
        """对比 SCHEMA 与现有表，自动补齐可空字段。"""
        existing = self._existing_columns(conn)
        added: list[str] = []

        with conn:
            for name, ddl in self.SCHEMA.items():
                if name in existing or name in ("id", "created_at"):
                    continue
                if any(tok in ddl.upper() for tok in _ALTER_FORBIDDEN):
                    print(
                        f"[警告] 字段 `{name} {ddl}` 含 ALTER 不支持的约束，"
                        f"请手工迁移。",
                        file=sys.stderr,
                    )
                    continue
                conn.execute(f"ALTER TABLE bills ADD COLUMN {name} {ddl};")
                added.append(name)

            # 老记录新字段 = NULL → 回填 '' 与解析层"空值填 ''"对齐
            for name in added:
                conn.execute(f"UPDATE bills SET {name} = '' WHERE {name} IS NULL;")

        for name in added:
            print(f"[迁移] bills 表新增字段: {name}")

    # ---- 批量去重入库 ----
    @classmethod
    def _is_valid_record(cls, record: dict) -> bool:
        for col in cls.REQUIRED_COLUMNS:
            value = record.get(col)
            if value is None:
                return False
            if str(value).strip().lower() in cls._INVALID_TEXT_VALUES:
                return False
        try:
            float(record["amount"])
        except (TypeError, ValueError):
            return False
        return True

    def insert_bills(self, df: pd.DataFrame) -> dict[str, int]:
        stats = {"inserted": 0, "duplicated": 0, "skipped": 0}
        if df is None or df.empty:
            return stats

        records = df.to_dict("records")
        if not records:
            return stats

        conn = self.connect()
        try:
            valid_records: list[dict] = []
            for record in records:
                if not self._is_valid_record(record):
                    stats["skipped"] += 1
                    continue
                record["amount"] = float(record["amount"])
                record["transaction_id"] = str(record["transaction_id"]).strip()
                valid_records.append(record)

            if not valid_records:
                return stats

            existing_ids = self._fetch_existing_ids(
                conn, [r["transaction_id"] for r in valid_records]
            )
            rows: list[tuple] = []
            for record in valid_records:
                tid = record["transaction_id"]
                if tid in existing_ids:
                    stats["duplicated"] += 1
                    continue
                existing_ids.add(tid)
                # get(col, "") 兜底：老 Parser 没输出的列自动补空
                rows.append(tuple(record.get(col, "") for col in self.COLUMNS))

            if rows:
                with conn:
                    conn.executemany(self._insert_sql, rows)
                stats["inserted"] = len(rows)
        except sqlite3.Error as exc:
            raise DBError(f"账单入库失败: {exc}") from exc
        return stats

    def insert_drafts(self, df: pd.DataFrame) -> dict[str, int]:
        """写入速记草稿表（仅记一笔记录，不进入 bills）。"""
        stats = {"inserted": 0, "skipped": 0}
        if df is None or df.empty:
            return stats

        rows: list[tuple] = []
        for record in df.to_dict("records"):
            transaction_id = str(record.get("transaction_id") or "").strip()
            trade_time = str(record.get("trade_time") or "").strip()
            income_expense = str(record.get("income_expense") or "").strip()
            try:
                amount = round(float(record.get("amount")), 2)
            except (TypeError, ValueError):
                stats["skipped"] += 1
                continue

            if (
                not transaction_id
                or not trade_time
                or not income_expense
                or amount <= 0
            ):
                stats["skipped"] += 1
                continue

            rows.append((
                transaction_id,
                trade_time,
                income_expense,
                amount,
                str(record.get("category") or ""),
                str(record.get("platform") or ""),
                str(record.get("remark") or ""),
            ))

        if not rows:
            return stats

        conn = self.connect()
        try:
            sql = (
                f"INSERT INTO quick_drafts ({', '.join(self.DRAFT_COLUMNS)}) "
                f"VALUES ({', '.join(['?'] * len(self.DRAFT_COLUMNS))});"
            )
            with conn:
                conn.executemany(sql, rows)
            stats["inserted"] = len(rows)
        except sqlite3.Error as exc:
            raise DBError(f"速记草稿保存失败: {exc}") from exc
        return stats

    def _fetch_existing_ids(
        self, conn: sqlite3.Connection, transaction_ids: list[str]
    ) -> set[str]:
        existing: set[str] = set()
        for i in range(0, len(transaction_ids), self._CHUNK_SIZE):
            chunk = transaction_ids[i: i + self._CHUNK_SIZE]
            placeholders = ", ".join(["?"] * len(chunk))
            cursor = conn.execute(
                f"SELECT transaction_id FROM bills WHERE transaction_id IN ({placeholders});",
                chunk,
            )
            existing.update(row[0] for row in cursor.fetchall())
        return existing
    # ---- 查询 ----
    def query_bills(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        platform: str | None = None,
        income_expense: str | None = None,
        keyword: str | None = None,
    ) -> pd.DataFrame:
        """按条件查询账单，返回列顺序与 COLUMNS 一致的 DataFrame。

        Args:
            start_date: 起始日期，"YYYY-MM-DD" 或完整时间
            end_date:   结束日期；仅日期时包含当天 23:59:59
            platform:   平台中文值（"微信" / "支付宝"）
            income_expense: "收入" / "支出"
            keyword:    在交易对方、商品说明、备注中模糊匹配
        """
        sql = f"SELECT {', '.join(self.COLUMNS)} FROM bills WHERE 1=1"
        params: list[str] = []

        if start_date:
            sql += " AND trade_time >= ?"
            params.append(self._normalize_date(start_date, end_of_day=False))
        if end_date:
            sql += " AND trade_time <= ?"
            params.append(self._normalize_date(end_date, end_of_day=True))
        if platform:
            sql += " AND platform = ?"
            params.append(platform)
        if income_expense:
            sql += " AND income_expense = ?"
            params.append(income_expense)
        if keyword:
            like = f"%{keyword}%"
            sql += (
                " AND (counterparty LIKE ? OR goods_description LIKE ?"
                " OR remark LIKE ?)"
            )
            params.extend([like, like, like])

        sql += " ORDER BY trade_time ASC"
        conn = self.connect()
        try:
            return pd.read_sql_query(sql, conn, params=params)
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise DBError(f"账单查询失败: {exc}") from exc

    @staticmethod
    def _normalize_date(value: str, end_of_day: bool) -> str:
        value = value.strip()
        if len(value) == 10:
            return f"{value} 23:59:59" if end_of_day else f"{value} 00:00:00"
        return value

    def query_drafts(self, limit: int | None = None) -> pd.DataFrame:
        """查询速记草稿，最新添加的排在最前（id 倒序）。"""
        sql = (
            f"SELECT {', '.join(self.DRAFT_COLUMNS)} FROM quick_drafts "
            "ORDER BY id DESC"
        )
        if limit:
            sql += f" LIMIT {int(limit)}"
        sql += ";"
        conn = self.connect()
        try:
            return pd.read_sql_query(sql, conn)
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise DBError(f"速记草稿查询失败: {exc}") from exc

    def delete_bill(self, transaction_id: str) -> int:
        """删除一条正式账单，返回受影响行数。"""
        conn = self.connect()
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM bills WHERE transaction_id = ?;",
                    (str(transaction_id),),
                )
            return cursor.rowcount
        except sqlite3.Error as exc:
            raise DBError(f"账单删除失败: {exc}") from exc

    def delete_draft(self, transaction_id: str) -> int:
        """删除一条速记草稿，返回受影响行数。"""
        conn = self.connect()
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM quick_drafts WHERE transaction_id = ?;",
                    (str(transaction_id),),
                )
            return cursor.rowcount
        except sqlite3.Error as exc:
            raise DBError(f"速记草稿删除失败: {exc}") from exc

    def update_categories(self, mapping: dict[str, str]) -> int:
        """批量更新账单分类，返回提交的条数。

        Args:
            mapping: {transaction_id: category}
        """
        if not mapping:
            return 0

        rows = [
            (category, transaction_id)
            for transaction_id, category in mapping.items()
        ]
        conn = self.connect()
        try:
            with conn:
                conn.executemany(
                    "UPDATE bills SET category = ? WHERE transaction_id = ?;",
                    rows,
                )
        except sqlite3.Error as exc:
            raise DBError(f"账单分类更新失败: {exc}") from exc
        return len(rows)