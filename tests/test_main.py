import sqlite3
from types import SimpleNamespace

import pytest

import main
from database.db_manager import DEFAULT_DB_PATH

HEADER = (
    "交易时间,交易类型,交易对方,商品,收/支,金额(元),支付方式,当前状态,"
    "交易单号,商户单号,备注"
)
ROW = (
    "2024-01-01 12:00:00,商户消费,某便利店,矿泉水,支出,¥3.00,零钱,"
    "支付成功,4200001234202401011234567890,1000001,/"
)


def test_arg_parser_defaults():
    args = main.build_arg_parser().parse_args(["bill.csv"])

    assert args.file == "bill.csv"
    assert args.platform is None
    assert args.report is False
    assert args.classify is False
    assert args.reclassify is False
    assert args.ai is False
    assert args.backup is False
    assert args.export is None
    assert args.db == DEFAULT_DB_PATH


def test_invalid_platform_exits_with_code_2(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "sys.argv", ["main.py", str(tmp_path / "bill.csv"), "--platform", "bank"]
    )

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 2


def test_missing_file_exits_with_code_1(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "sys.argv", ["main.py", str(tmp_path / "not_exists.csv")]
    )

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 1


def test_successful_import(monkeypatch, tmp_path):
    bill = tmp_path / "wechat.csv"
    bill.write_text("\n".join([HEADER, ROW]), encoding="utf-8")
    db_path = tmp_path / "a.db"
    monkeypatch.setattr(
        "sys.argv", ["main.py", str(bill), "--db", str(db_path)]
    )

    main.main()

    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT count(*) FROM bills").fetchone()[0]
    conn.close()
    assert count == 1

def test_value_error_exits_with_code_2(monkeypatch, tmp_path):
    bill = tmp_path / "bill.csv"
    bill.write_text("placeholder", encoding="utf-8")

    def _raise_value_error(*args, **kwargs):
        raise ValueError("模拟参数错误")

    monkeypatch.setattr(main, "import_bill", _raise_value_error)
    monkeypatch.setattr("sys.argv", ["main.py", str(bill)])

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 2

def test_missing_file_without_report_exits_with_code_2(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py"])

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 2


def test_report_prints_summary(monkeypatch, tmp_path, capsys):
    bill = tmp_path / "wechat.csv"
    bill.write_text("\n".join([HEADER, ROW]), encoding="utf-8")
    db_path = tmp_path / "a.db"

    monkeypatch.setattr(
        "sys.argv", ["main.py", str(bill), "--db", str(db_path)]
    )
    main.main()
    capsys.readouterr()

    monkeypatch.setattr(
        "sys.argv", ["main.py", "--report", "--db", str(db_path)]
    )
    main.main()

    output = capsys.readouterr().out
    assert "账单报表" in output
    assert "笔数：1" in output
    assert "按月汇总" in output
    assert "按平台汇总" in output

def test_classify_flag_calls_classifier(monkeypatch, tmp_path):
    calls = {}

    def _fake_classify(db_path, overwrite=False):
        calls["db_path"] = db_path
        calls["overwrite"] = overwrite
        return {"updated": 2, "skipped": 0}

    monkeypatch.setattr(main, "classify_database", _fake_classify)
    monkeypatch.setattr(
        "sys.argv", ["main.py", "--classify", "--db", str(tmp_path / "a.db")]
    )

    main.main()

    assert calls["overwrite"] is False
    assert calls["db_path"] == str(tmp_path / "a.db")


def test_reclassify_flag_sets_overwrite(monkeypatch, tmp_path):
    calls = {}

    def _fake_classify(db_path, overwrite=False):
        calls["overwrite"] = overwrite
        return {"updated": 0, "skipped": 0}

    monkeypatch.setattr(main, "classify_database", _fake_classify)
    monkeypatch.setattr(
        "sys.argv", ["main.py", "--reclassify", "--db", str(tmp_path / "a.db")]
    )

    main.main()

    assert calls["overwrite"] is True

def test_ai_flag_calls_service(monkeypatch, tmp_path):
    calls = {}

    def _fake_analyze(db_path, start_date=None, end_date=None, platform=None):
        calls["db_path"] = db_path
        return SimpleNamespace(
            content="分析结果",
            model="deepseek-chat",
            generated_at="2026-11-14 20:00:00",
        )

    monkeypatch.setattr(main, "analyze_bills", _fake_analyze)
    monkeypatch.setattr(
        "sys.argv", ["main.py", "--ai", "--db", str(tmp_path / "a.db")]
    )

    main.main()

    assert calls["db_path"] == str(tmp_path / "a.db")

def test_backup_flag_calls_exporter(monkeypatch, tmp_path):
    calls = {}

    def _fake_backup(db_path, *args, **kwargs):
        calls["db_path"] = db_path
        return tmp_path / "backup.db"

    monkeypatch.setattr(main, "backup_database", _fake_backup)
    monkeypatch.setattr(
        "sys.argv", ["main.py", "--backup", "--db", str(tmp_path / "a.db")]
    )

    main.main()

    assert calls["db_path"] == str(tmp_path / "a.db")


def test_export_flag_calls_exporter(monkeypatch, tmp_path):
    bill = tmp_path / "wechat.csv"
    bill.write_text("\n".join([HEADER, ROW]), encoding="utf-8")
    db_path = str(tmp_path / "a.db")

    monkeypatch.setattr("sys.argv", ["main.py", str(bill), "--db", db_path])
    main.main()

    calls = {}

    def _fake_export(df, *args, **kwargs):
        calls["rows"] = len(df)
        return tmp_path / "bills.csv"

    monkeypatch.setattr(main, "export_bills_csv", _fake_export)
    monkeypatch.setattr(
        "sys.argv", ["main.py", "--export", "csv", "--db", db_path]
    )

    main.main()

    assert calls["rows"] == 1