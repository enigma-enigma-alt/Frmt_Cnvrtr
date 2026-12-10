import json

from frmt_cnvrtr.settings import Settings, load_settings, save_settings, settings_path


def test_defaults_when_missing():
    s = load_settings()
    assert s.theme == "system"
    assert s.check_updates is True


def test_round_trip_with_unicode_path():
    s = Settings(theme="dark", output_mode="folder", last_output_dir="C:/Ünïcödé folder/ 输出 ")
    save_settings(s)
    loaded = load_settings()
    assert loaded.theme == "dark"
    assert loaded.output_mode == "folder"
    assert loaded.last_output_dir == "C:/Ünïcödé folder/ 输出 "


def test_corrupt_file_falls_back_to_defaults():
    p = settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{not json", encoding="utf-8")
    assert load_settings() == Settings()


def test_bad_values_are_repaired_and_unknown_keys_ignored():
    p = settings_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps({"theme": "purple", "check_updates": "yes", "future_key": 1}), encoding="utf-8"
    )
    s = load_settings()
    assert s.theme == "system"
    assert s.check_updates is True
