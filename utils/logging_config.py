from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(
    log_dir: str | Path | None = None, level: int = logging.INFO
) -> logging.Logger:
    """初始化日志：输出到控制台与 data/logs/app.log（滚动，最多 5 份）。

    重复调用安全（只配置一次）。
    """
    project_root = Path(__file__).resolve().parents[1]
    target = Path(log_dir) if log_dir else project_root / "data" / "logs"
    target.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger()
    if getattr(logger, "_moneytrace_configured", False):
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    file_handler = RotatingFileHandler(
        target / "app.log",
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    logger._moneytrace_configured = True  # type: ignore[attr-defined]
    return logger