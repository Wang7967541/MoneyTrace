import pytest

from core.parser.alipay_parser import AliPayBillParser
from core.parser.base_parser import BaseBillParser
from utils.exceptions import BillParseError

APP_HEADER = (
    "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,"
    "交易状态,交易订单号,商家订单号,备注"
)
APP_ROW = (
    "2024-01-01 10:00:00,日用百货,某超市,shop@example.com,日用品,支出,25.50,"
    "余额宝,交易成功,2024010122001234567890123,SHOP001,"
)
APP_CLOSED = (
    "2024-01-02 10:00:00,日用百货,某超市,shop@example.com,日用品,支出,10.00,"
    "余额宝,交易关闭,2024010222001234567890999,SHOP009,"
)

WEB_HEADER = (
    "交易号,商家订单号,交易创建时间,付款时间,最近修改时间,交易来源地,类型,"
    "交易对方,商品名称,金额（元）,收/支,交易状态,服务费（元）,成功退款（元）,"
    "备注,资金状态"
)
WEB_ROW = (
    "202401011234567890,SHOP001,2024-01-01 10:00:00,2024-01-01 10:01:00,"
    "2024-01-01 10:01:00,支付宝网站,即时到账交易,某超市,日用品,25.50,支出,"
    "交易成功,0.00,0.00,,已支出"
)


def _write(tmp_path, text, name="alipay.csv", encoding="utf-8"):
    file = tmp_path / name
    file.write_text(text, encoding=encoding)
    return file


def test_app_format(tmp_path):
    text = "\n".join([
        "支付宝交易记录明细查询",
        "账号:[test@example.com]",
        "起始日期:[2024-01-01 00:00:00]    终止日期:[2024-02-01 00:00:00]",
        APP_HEADER,
        APP_ROW,
        APP_CLOSED,
    ])

    df = AliPayBillParser().parse(_write(tmp_path, text))

    assert len(df) == 1
    assert df.iloc[0]["transaction_id"] == "2024010122001234567890123"
    assert df.iloc[0]["counterparty_account"] == "shop@example.com"
    assert df.iloc[0]["platform"] == "支付宝"


def test_web_format(tmp_path):
    text = "\n".join([
        "支付宝交易记录明细查询",
        "账号:[test@example.com]",
        WEB_HEADER,
        WEB_ROW,
    ])

    df = AliPayBillParser().parse(_write(tmp_path, text))

    assert len(df) == 1
    assert df.iloc[0]["transaction_id"] == "202401011234567890"
    assert df.iloc[0]["amount"] == 25.5
    assert df.iloc[0]["payment_method"] == ""


def test_amount_cleaning():
    parser = AliPayBillParser()

    assert parser._clean_amount("¥1,234.50") == 1234.5
    assert parser._clean_amount("￥0.10") == 0.1
    assert parser._clean_amount("/") is None
    assert parser._clean_amount("abc") is None


def test_empty_file_raises_parse_error(tmp_path):
    with pytest.raises(BillParseError):
        AliPayBillParser().parse(_write(tmp_path, ""))


def test_missing_header_raises_parse_error(tmp_path):
    with pytest.raises(BillParseError):
        AliPayBillParser().parse(_write(tmp_path, "无关内容\n第二行"))


def test_file_not_found_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        AliPayBillParser().parse(tmp_path / "not_exists.csv")


def test_base_parser_is_abstract():
    with pytest.raises(TypeError):
        BaseBillParser()

def test_refund_status_is_kept(tmp_path):
    refund = (
        "2024-01-01 10:00:00,日用百货,某超市,shop@example.com,日用品,支出,10.00,"
        "余额宝,退款成功,2024010122001234567890777,SHOP007,"
    )

    df = AliPayBillParser().parse(
        _write(tmp_path, "\n".join([APP_HEADER, refund]))
    )

    assert len(df) == 1
    assert df.iloc[0]["trade_status"] == "退款成功"
    assert df.iloc[0]["amount"] == 10.0