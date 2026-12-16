import shutil
from datetime import time
from pathlib import Path

import pytest

from charmlab_status.config import load, read_env

HERE = Path(__file__).resolve().parents[1]


def test_examples_load(tmp_path):
    shutil.copy(HERE / "charmlab-status.example.toml", tmp_path / "charmlab-status.toml")
    shutil.copy(HERE / "services.example.toml", tmp_path / "services.toml")
    (tmp_path / "secrets.env").write_text("# comment\nALERTS_TOKEN=abc\nHEALTH_TOKEN='xyz'\n")
    c = load(tmp_path)
    assert c.language == "en"
    assert c.port == 8080
    assert c.thresholds.temperature_critical_c == 80
    assert c.display.backlight_off == time(23, 0)
    assert [s.name for s in c.services] == ["web-app", "api"]
    assert c.services[0].exposed and c.services[1].type == "tcp"
    assert (c.alerts_token, c.health_token) == ("abc", "xyz")


def test_bad_service_type(tmp_path):
    shutil.copy(HERE / "charmlab-status.example.toml", tmp_path / "charmlab-status.toml")
    (tmp_path / "services.toml").write_text('[[service]]\nname = "x"\ntype = "udp"\ntarget = "1"\n')
    with pytest.raises(ValueError):
        load(tmp_path)


def test_http_service_needs_http_scheme(tmp_path):
    shutil.copy(HERE / "charmlab-status.example.toml", tmp_path / "charmlab-status.toml")
    (tmp_path / "services.toml").write_text('[[service]]\nname = "x"\ntype = "http"\ntarget = "file:///etc/passwd"\n')
    with pytest.raises(ValueError):
        load(tmp_path)


def test_alerts_endpoint_needs_https(tmp_path):
    text = (HERE / "charmlab-status.example.toml").read_text(encoding="utf-8")
    (tmp_path / "charmlab-status.toml").write_text(text.replace('endpoint = "https://', 'endpoint = "http://'))
    with pytest.raises(ValueError, match="https"):
        load(tmp_path)


def test_missing_env_is_empty(tmp_path):
    assert read_env(tmp_path / "none.env") == {}
