from datetime import datetime

import pytest

from utils.user_settings import (
    get_assets,
    get_assets_updated_at,
    get_total_assets,
    load_user_settings,
    save_user_settings,
    set_assets,
)


def test_default_assets(tmp_path):
    path = tmp_path / "settings.json"

    assert get_assets(path) == {
        "wechat_assets": 0.0,
        "alipay_assets": 0.0,
        "other_assets": 0.0,
    }
    assert get_total_assets(path) == 0.0


def test_set_and_get_assets(tmp_path):
    path = tmp_path / "settings.json"

    values = set_assets(100, 200, 50, path)

    assert values == {
        "wechat_assets": 100.0,
        "alipay_assets": 200.0,
        "other_assets": 50.0,
    }
    assert get_assets(path) == values
    assert get_total_assets(path) == 350.0


def test_negative_rejected(tmp_path):
    with pytest.raises(ValueError):
        set_assets(-1, 0, 0, tmp_path / "settings.json")


def test_legacy_total_assets_becomes_other(tmp_path):
    path = tmp_path / "settings.json"
    save_user_settings({"total_assets": 88.0}, path)

    assert get_assets(path)["other_assets"] == 88.0
    assert get_total_assets(path) == 88.0


def test_invalid_file_returns_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("not-json", encoding="utf-8")

    assert get_total_assets(path) == 0.0


def test_preserves_other_settings(tmp_path):
    path = tmp_path / "settings.json"
    save_user_settings({"other": 1}, path)

    set_assets(1, 2, 3, path)

    settings = load_user_settings(path)
    assert settings["other"] == 1
    assert settings["wechat_assets"] == 1.0
    assert "total_assets" not in settings

def test_set_assets_records_second_precision_timestamp(tmp_path):
    path = tmp_path / "settings.json"

    set_assets(1, 2, 3, path)

    updated_at = get_assets_updated_at(path)
    parsed = datetime.strptime(updated_at, "%Y-%m-%d %H:%M:%S")
    assert parsed.year >= 2020


def test_updated_at_empty_for_legacy_settings(tmp_path):
    path = tmp_path / "settings.json"
    save_user_settings({"total_assets": 88.0}, path)

    assert get_assets_updated_at(path) == ""