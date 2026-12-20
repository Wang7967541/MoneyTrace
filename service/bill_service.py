#从Python内置的路径处理标准库pathlib中导入Path类
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from core.classifier.rule_classifier import classify_dataframe
from core.parser.wechat_parser import WeChatBillParser
from core.parser.alipay_parser import AliPayBillParser
from database.db_manager import DBManager, DEFAULT_DB_PATH

# 平台 -> 解析器类 的注册表
PARSER_REGISTRY = {
    "wechat": WeChatBillParser,
    "alipay": AliPayBillParser,
}

# 平台 -> 中文标签（仅用于日志）
PLATFORM_LABEL = {"wechat": "微信", "alipay": "支付宝"}


def import_bill(
    file_path: str,
    platform: str = "wechat",
    db_path: str = DEFAULT_DB_PATH,
    progress=None,
) -> dict[str, int]:
    """通用账单导入：解析任意平台账单并入库。

    Args:
        file_path: 账单文件路径
        platform:  账单平台，'wechat' 或 'alipay'
        db_path:   数据库路径
        progress:  可选进度回调 progress(percent:int, message:str)

    Returns:
        {"inserted": ..., "duplicated": ..., "skipped": ...}
    """

    def report(percent: int, message: str) -> None:
        if progress is not None:
            try:
                progress(percent, message)
            except Exception:
                pass

    if platform not in PARSER_REGISTRY:
        raise ValueError(
            f"不支持的账单平台: {platform}，可选: {list(PARSER_REGISTRY)}"
        )

    label = PLATFORM_LABEL[platform]
    logger.info("[1/3] 正在解析%s账单：%s", label, file_path)
    report(10, f"正在解析{label}账单…")

    df = PARSER_REGISTRY[platform]().parse(file_path)
    df = classify_dataframe(df)
    logger.info("解析完成，有效记录 %d 条", len(df))
    report(50, f"解析完成，共 {len(df)} 条，正在写入数据库…")

    logger.info("[2/3] 正在写入数据库：%s", Path(db_path).resolve())
    with DBManager(db_path) as db:
        db.init_table()      # ← 第一次跑老库会自动 ALTER 加字段
        stats = db.insert_bills(df)

    report(100, "导入完成")
    logger.info("[3/3] 导入完成")
    return stats


# ---- 兼容旧调用点：保留原名，内部转发 ----
def import_wechat_bill(
    file_path: str, db_path: str = DEFAULT_DB_PATH
) -> dict[str, int]:
    return import_bill(file_path, platform="wechat", db_path=db_path)