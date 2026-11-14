from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from database.db_manager import PROJECT_ROOT

DEFAULT_BACKUP_DIR = PROJECT_ROOT / "data" / "backups"
DEFAULT_EXPORT_DIR = PROJECT_ROOT / "data" / "exports"
DEFAULT_BACKUP_KEEP = 10

EXPORT_LABELS: dict[str, str] = {
    "transaction_id": "交易单号",
    "trade_time": "交易时间",
    "trade_type": "交易类型",
    "counterparty": "交易对方",
    "counterparty_account": "对方账号",
    "goods_description": "商品说明",
    "income_expense": "收支",
    "amount": "金额",
    "payment_method": "支付方式",
    "trade_status": "交易状态",
    "merchant_id": "商户单号",
    "remark": "备注",
    "category": "分类",
    "platform": "平台",
}


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def _localize(df: pd.DataFrame) -> pd.DataFrame:
    columns = [name for name in EXPORT_LABELS if name in df.columns]
    return df.loc[:, columns].rename(columns=EXPORT_LABELS)


def _export_target(suffix: str, export_dir: str | Path | None) -> Path:
    directory = Path(export_dir) if export_dir else DEFAULT_EXPORT_DIR
    return directory / f"moneytrace_账单_{_timestamp()}.{suffix}"


def backup_database(
    db_path: str,
    backup_dir: str | Path | None = None,
    keep: int = DEFAULT_BACKUP_KEEP,
) -> Path:
    """用 SQLite 备份 API 生成一致性快照（兼容 WAL 模式）。

    Returns:
        备份文件路径
    """
    source = Path(db_path)
    if not source.exists():
        raise FileNotFoundError(f"数据库不存在：{source.resolve()}")

    target_dir = Path(backup_dir) if backup_dir else DEFAULT_BACKUP_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{source.stem}_{_timestamp()}.db"

    source_conn = sqlite3.connect(source)
    target_conn = sqlite3.connect(target)
    try:
        source_conn.backup(target_conn)
    except sqlite3.Error as exc:
        target.unlink(missing_ok=True)
        raise OSError(f"备份数据库失败: {exc}") from exc
    finally:
        target_conn.close()
        source_conn.close()

    _cleanup_old_backups(target_dir, source.stem, keep)
    return target


def _cleanup_old_backups(
    directory: Path, stem: str, keep: int
) -> None:
    if keep <= 0:
        return

    backups = sorted(
        directory.glob(f"{stem}_*.db"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for old in backups[keep:]:
        try:
            old.unlink()
        except OSError:
            pass


def export_bills_csv(
    df: pd.DataFrame,
    path: str | Path | None = None,
    export_dir: str | Path | None = None,
) -> Path:
    target = Path(path) if path else _export_target("csv", export_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    _localize(df).to_csv(target, index=False, encoding="utf-8-sig")
    return target


def export_bills_excel(
    df: pd.DataFrame,
    path: str | Path | None = None,
    export_dir: str | Path | None = None,
) -> Path:
    target = Path(path) if path else _export_target("xlsx", export_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    _localize(df).to_excel(target, index=False)
    return target