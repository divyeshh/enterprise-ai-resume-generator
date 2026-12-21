import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_prometheus_config_loads() -> None:
    config = yaml.safe_load(
        (ROOT / "monitoring" / "prometheus" / "prometheus.yml").read_text(
            encoding="utf-8"
        )
    )
    assert config["scrape_configs"][0]["metrics_path"] == "/metrics"
    assert config["scrape_configs"][0]["static_configs"][0]["targets"]


def test_prometheus_alert_rules_load() -> None:
    config = yaml.safe_load(
        (ROOT / "monitoring" / "prometheus" / "alerts.yml").read_text(
            encoding="utf-8"
        )
    )
    alerts = config["groups"][0]["rules"]
    assert alerts
    assert all("alert" in alert for alert in alerts)


def test_grafana_dashboard_json_is_valid() -> None:
    directory = ROOT / "monitoring" / "grafana" / "dashboards"
    for path in directory.glob("*.json"):
        dashboard = json.loads(path.read_text(encoding="utf-8"))
        assert dashboard["title"]
        assert dashboard["panels"]
