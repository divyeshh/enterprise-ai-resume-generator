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


def test_prometheus_is_independent_and_integrations_are_optional() -> None:
    compose = yaml.safe_load(
        (ROOT / "docker-compose.monitoring.yml").read_text(encoding="utf-8")
    )
    services = compose["services"]
    assert not services["prometheus"].get("depends_on")
    assert "alerts" in services["alertmanager"]["profiles"]
    assert "alerts" in services["receiver"]["profiles"]
    assert "grafana" not in services
    optional = yaml.safe_load(
        (ROOT / "docker-compose.monitoring.grafana.yml").read_text(encoding="utf-8")
    )
    assert "grafana" in optional["services"]
    assert "grafana_data" in optional["volumes"]
