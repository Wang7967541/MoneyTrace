import pytest

from database.db_manager import DBManager
from service.bill_service import import_bill, import_wechat_bill

HEADER = (
    "交易时间,交易类型,交易对方,商品,收/支,金额(元),支付方式,当前状态,"
    "交易单号,商户单号,备注"
)
ROW_EXPENSE = (
    "2024-01-01 12:00:00,商户消费,某便利店,矿泉水,支出,¥3.00,零钱,"
    "支付成功,4200001234202401011234567890,1000001,/"
)
ROW_INCOME = (
    "2024-01-02 08:30:00,转账,张三,/,收入,¥100.00,零钱,"
    "已存入零钱,4200001234202401029999999999,1000002,工资"
)


def _make_wechat_bill(tmp_path):
    bill = tmp_path / "wechat.csv"
    bill.write_text("\n".join([HEADER, ROW_EXPENSE, ROW_INCOME]), encoding="utf-8")
    return bill


def test_unknown_platform_raises_value_error(tmp_path):
    with pytest.raises(ValueError):
        import_bill(
            str(tmp_path / "any.csv"),
            platform="bank",
            db_path=str(tmp_path / "a.db"),
        )


def test_import_bill_end_to_end(tmp_path):
    bill = _make_wechat_bill(tmp_path)

    stats = import_bill(
        str(bill), platform="wechat", db_path=str(tmp_path / "a.db")
    )

    assert stats == {"inserted": 2, "duplicated": 0, "skipped": 0}


def test_second_import_is_deduplicated(tmp_path):
    bill = _make_wechat_bill(tmp_path)
    db_path = str(tmp_path / "a.db")

    import_bill(str(bill), platform="wechat", db_path=db_path)
    stats = import_bill(str(bill), platform="wechat", db_path=db_path)

    assert stats == {"inserted": 0, "duplicated": 2, "skipped": 0}


def test_import_wechat_bill_compat(tmp_path):
    bill = _make_wechat_bill(tmp_path)

    stats = import_wechat_bill(str(bill), db_path=str(tmp_path / "a.db"))

    assert stats["inserted"] == 2

def test_import_assigns_categories(tmp_path):
    bill = _make_wechat_bill(tmp_path)
    db_path = str(tmp_path / "a.db")

    import_bill(str(bill), platform="wechat", db_path=db_path)

    with DBManager(db_path) as db:
        rows = db.query_bills()

    assert "category" in rows.columns
    assert rows["category"].str.len().gt(0).all()