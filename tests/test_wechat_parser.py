import pandas as pd
import pytest

from core.parser.wechat_parser import WeChatBillParser
from utils.exceptions import BillParseError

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


def _write(tmp_path, text, name="bill.csv", encoding="utf-8"):
    file = tmp_path / name
    file.write_text(text, encoding=encoding)
    return file


def test_short_preamble_rows_do_not_drop_transactions(tmp_path):
    text = "\n".join([
        "微信支付账单明细",
        "微信昵称：[测试用户]",
        "导出类型：[全部]",
        "----------------------微信支付账单明细列表--------------------",
        HEADER,
        ROW_EXPENSE,
        ROW_INCOME,
    ])

    df = WeChatBillParser().parse(_write(tmp_path, text))

    assert len(df) == 2
    assert df.iloc[0]["transaction_id"] == "4200001234202401011234567890"
    assert df.iloc[1]["income_expense"] == "收入"


def test_scientific_notation_id_is_kept_verbatim(tmp_path):
    scientific_id = "4.2000012342024010112345678e+27"
    row = (
        "2024-01-01 12:00:00,商户消费,某店,商品,支出,1.00,零钱,支付成功,"
        f"{scientific_id},1000001,"
    )

    df = WeChatBillParser().parse(_write(tmp_path, "\n".join([HEADER, row])))

    assert len(df) == 1
    assert df.iloc[0]["transaction_id"] == scientific_id


def test_gbk_encoded_file(tmp_path):
    gbk_row = ROW_EXPENSE.replace("¥", "￥")
    df = WeChatBillParser().parse(
        _write(tmp_path, "\n".join([HEADER, gbk_row]), encoding="gbk")
    )
    assert len(df) == 1
    assert df.iloc[0]["platform"] == "微信"


def test_closed_transaction_is_filtered(tmp_path):
    closed = (
        "2024-01-01 12:00:00,商户消费,某店,商品,支出,1.00,零钱,"
        "交易关闭,4200001234202401010000000001,1000003,"
    )

    df = WeChatBillParser().parse(
        _write(tmp_path, "\n".join([HEADER, closed, ROW_INCOME]))
    )

    assert len(df) == 1
    assert df.iloc[0]["income_expense"] == "收入"


def test_neutral_transaction_is_filtered(tmp_path):
    neutral = (
        "2024-01-01 12:00:00,其他,某店,商品,/,1.00,零钱,"
        "支付成功,4200001234202401010000000002,1000004,"
    )

    df = WeChatBillParser().parse(
        _write(tmp_path, "\n".join([HEADER, neutral, ROW_EXPENSE]))
    )

    assert len(df) == 1
    assert df.iloc[0]["income_expense"] == "支出"


def test_missing_header_raises_parse_error(tmp_path):
    with pytest.raises(BillParseError):
        WeChatBillParser().parse(_write(tmp_path, "随便,写点\n内容"))


def test_file_not_found_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        WeChatBillParser().parse(tmp_path / "not_exists.csv")


def test_xlsx_support(tmp_path):
    rows = [
        ["微信支付账单明细"],
        HEADER.split(","),
        [
            "2024-01-01 12:00:00", "商户消费", "某便利店", "矿泉水", "支出",
            "¥3.00", "零钱", "支付成功", "4200001234202401011234567890",
            "1000001", "/",
        ],
    ]
    file = tmp_path / "bill.xlsx"
    pd.DataFrame(rows).to_excel(file, header=False, index=False)

    df = WeChatBillParser().parse(file)

    assert len(df) == 1
    assert df.iloc[0]["platform"] == "微信"

def test_legacy_xls_is_rejected_with_clear_message(tmp_path):
    file = tmp_path / "bill.xls"
    file.write_bytes(b"\xd0\xcf\x11\xe0")

    with pytest.raises(BillParseError, match="仅支持"):
        WeChatBillParser().parse(file)


def test_refund_expense_and_refund_income_are_both_kept(tmp_path):
    refund_out = (
        "2024-01-01 12:00:00,商户消费,某店,商品,支出,45.00,零钱,"
        "已全额退款,4200001234202401010000000011,1000011,"
    )
    refund_in = (
        "2024-01-01 12:05:00,某店-退款,某店,/,收入,45.00,零钱,"
        "已全额退款,4200001234202401010000000012,1000012,"
    )

    df = WeChatBillParser().parse(
        _write(tmp_path, "\n".join([HEADER, refund_out, refund_in]))
    )

    assert len(df) == 2
    assert set(df["income_expense"]) == {"支出", "收入"}
    expense = df.loc[df["income_expense"] == "支出", "amount"].sum()
    income = df.loc[df["income_expense"] == "收入", "amount"].sum()
    assert income - expense == 0.0