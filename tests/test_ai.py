import json
import urllib.error

import pandas as pd
import pytest

from core.ai.analyzer import analyze_dataframe
from core.ai.llm_adapter import OpenAICompatibleClient, create_client
from core.ai.prompt_builder import build_messages, summarize_for_prompt
from service import ai_service
from utils.config import AIConfig, load_ai_config
from utils.exceptions import AIError


def _record(**overrides):
    record = {
        "transaction_id": "SECRET-ID",
        "trade_time": "2026-09-01 10:00:00",
        "trade_type": "商户消费",
        "counterparty": "某便利店",
        "counterparty_account": "SECRET-ACCOUNT",
        "goods_description": "矿泉水",
        "income_expense": "支出",
        "amount": 10.0,
        "payment_method": "零钱",
        "trade_status": "支付成功",
        "merchant_id": "SECRET-MERCHANT",
        "remark": "SECRET-REMARK",
        "category": "购物消费",
        "platform": "微信",
    }
    record.update(overrides)
    return record


def _df():
    return pd.DataFrame([
        _record(),
        _record(
            transaction_id="SECRET-ID-2",
            trade_time="2026-10-01 11:00:00",
            income_expense="收入",
            amount=100.0,
            category="转账红包",
            remark="SECRET-REMARK-2",
        ),
    ])


def _config(**overrides):
    values = {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "test-key",
        "model": "deepseek-chat",
        "timeout": 30,
        "send_merchant_details": True,
    }
    values.update(overrides)
    return AIConfig(**values)


class FakeClient:
    def __init__(self, content="分析结果"):
        self.content = content
        self.messages = None

    def chat(self, messages, **kwargs):
        self.messages = messages
        return self.content


class FakeResponse:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_config_reads_env_file(tmp_path):
    env = tmp_path / ".env"
    env.write_text(
        "AI_API_KEY=abc\n"
        "AI_MODEL=test-model\n"
        "AI_SEND_MERCHANT_DETAILS=false\n"
        "AI_TIMEOUT=15\n",
        encoding="utf-8",
    )

    config = load_ai_config(env)

    assert config.api_key == "abc"
    assert config.model == "test-model"
    assert config.send_merchant_details is False
    assert config.timeout == 15
    assert config.configured is True


def test_config_unconfigured_without_key(tmp_path):
    env = tmp_path / ".env"
    env.write_text("AI_API_KEY=\n", encoding="utf-8")

    assert load_ai_config(env).configured is False


def test_config_env_var_overrides_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("AI_API_KEY=file-key\n", encoding="utf-8")
    monkeypatch.setenv("AI_API_KEY", "env-key")

    assert load_ai_config(env).api_key == "env-key"


def test_config_defaults_are_safe(tmp_path):
    config = load_ai_config(tmp_path / "missing.env")

    assert config.base_url == "https://api.deepseek.com/v1"
    assert config.model == "deepseek-chat"
    assert config.timeout == 60
    assert config.send_merchant_details is True
    assert config.configured is False


def test_prompt_excludes_sensitive_fields():
    text = summarize_for_prompt(_df(), include_merchant=True)

    assert "SECRET-ID" not in text
    assert "SECRET-REMARK" not in text
    assert "SECRET-ACCOUNT" not in text
    assert "SECRET-MERCHANT" not in text
    assert "10:00:00" not in text
    assert "2026-09" in text
    assert "某便利店" in text


def test_prompt_without_merchant_hides_names():
    text = summarize_for_prompt(_df(), include_merchant=False)

    assert "某便利店" not in text
    assert "购物消费" in text


def test_prompt_contains_totals_and_categories():
    text = summarize_for_prompt(_df())

    assert "收入：100.00" in text
    assert "支出：10.00" in text
    assert "净额：90.00" in text
    assert "按分类" in text
    assert "按平台" in text


def test_build_messages_structure():
    text, messages = build_messages(_df())

    assert text
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert text in messages[1]["content"]


def test_prompt_empty_dataframe():
    assert summarize_for_prompt(pd.DataFrame()) == "暂无账单数据。"


def test_client_parses_response():
    def fake_urlopen(request, timeout=None):
        return FakeResponse(
            json.dumps({
                "choices": [{"message": {"content": "  hello  "}}],
            }).encode("utf-8")
        )

    client = OpenAICompatibleClient(
        "https://api.deepseek.com/v1", "key", "model", urlopen=fake_urlopen
    )

    assert client.chat([{"role": "user", "content": "hi"}]) == "hello"


def test_client_http_error_becomes_ai_error():
    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError("https://x", 401, "Unauthorized", {}, None)

    client = OpenAICompatibleClient(
        "https://x", "key", "model", urlopen=fake_urlopen
    )

    with pytest.raises(AIError, match="HTTP 401"):
        client.chat([])


def test_client_invalid_json_becomes_ai_error():
    def fake_urlopen(request, timeout=None):
        return FakeResponse(b"not-json")

    client = OpenAICompatibleClient(
        "https://x", "key", "model", urlopen=fake_urlopen
    )

    with pytest.raises(AIError, match="无法解析"):
        client.chat([])


def test_create_client_requires_api_key():
    with pytest.raises(AIError, match="AI_API_KEY"):
        create_client(_config(api_key=""))


def test_analyze_dataframe_uses_client():
    client = FakeClient("建议一\n- 控制外卖支出")

    result = analyze_dataframe(_df(), _config(), client=client)

    assert result.content == "建议一\n- 控制外卖支出"
    assert result.model == "deepseek-chat"
    assert "某便利店" in result.sent_summary
    assert result.generated_at


def test_analyze_dataframe_empty_raises():
    with pytest.raises(AIError, match="没有可分析的账单数据"):
        analyze_dataframe(pd.DataFrame(), _config(), client=FakeClient())


def test_ai_status_does_not_expose_key(monkeypatch):
    monkeypatch.setattr(ai_service, "load_ai_config", lambda: _config())

    status = ai_service.get_ai_status()

    assert status["configured"] is True
    assert "api_key" not in status


def test_analyze_bills_with_fake_client(monkeypatch, tmp_path):
    from database.db_manager import DBManager

    db_path = str(tmp_path / "a.db")
    with DBManager(db_path) as db:
        db.init_table()
        db.insert_bills(pd.DataFrame([_record()]))

    monkeypatch.setattr(ai_service, "load_ai_config", lambda: _config())

    result = ai_service.analyze_bills(db_path, client=FakeClient("ok"))

    assert result.content == "ok"


def test_analyze_bills_unconfigured(monkeypatch, tmp_path):
    monkeypatch.setattr(
        ai_service, "load_ai_config", lambda: _config(api_key="")
    )

    with pytest.raises(AIError, match="AI_API_KEY"):
        ai_service.analyze_bills(str(tmp_path / "a.db"))