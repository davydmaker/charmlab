from pathlib import Path

import pytest

from charmlab_status.config import Config, Service


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(
        language="en",
        services=(Service("web-app", "http", "http://127.0.0.1:1/", exposed=True), Service("db", "tcp", "127.0.0.1:1")),
        alerts_endpoint="https://alerts.example/alerts",
        alerts_token="a",
        health_token="secret-token",
        state_dir=tmp_path,
    )
