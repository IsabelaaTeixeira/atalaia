"""Breaks the database and follows the failure: metric, a single notification, runbook, trace, logs.

Run with `make monitoring-test`, with the environment of `make monitoring-up` running.
"""

import json
import subprocess
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).parent.parent
API = "http://127.0.0.1:8080"
PROMETHEUS = "http://127.0.0.1:9090"
ALERTMANAGER = "http://127.0.0.1:9093"
GRAFANA = "http://127.0.0.1:3000"
COMPOSE = ["docker", "compose", "-f", "local/compose.yaml", "-f", "local/monitoring.yaml"]


def get(url: str, **parameters: str):
    if parameters:
        url += "?" + urllib.parse.urlencode(parameters)
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.load(response)


def query(expression: str) -> list[dict]:
    return get(f"{PROMETHEUS}/api/v1/query", query=expression)["data"]["result"]


def logs(selector: str) -> list[dict]:
    """The lines of the last 15 minutes. Each one is its labels and metadata, plus the text."""
    found = get(
        f"{GRAFANA}/api/datasources/proxy/uid/loki/loki/api/v1/query_range", query=selector, since="15m", limit="200"
    )["data"]["result"]
    return [stream["stream"] | {"line": text} for stream in found for _, text in stream["values"]]


def send_payment() -> tuple[int, dict]:
    body = json.dumps(
        {"amount_cents": 1000, "currency": "BRL", "payer_id": "payer-1", "merchant_id": "merchant-1"}
    )
    request = urllib.request.Request(
        f"{API}/v1/payments",
        body.encode(),
        {"Content-Type": "application/json", "Idempotency-Key": str(uuid.uuid4())},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {}


def pay() -> int:
    return send_payment()[0]


def wait_for(description: str, check, seconds: int = 60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(1)
    raise AssertionError(f"{description} did not happen within {seconds} s")


def compose(*arguments: str) -> None:
    subprocess.run([*COMPOSE, *arguments], cwd=ROOT, check=True, capture_output=True)


class Monitoring(unittest.TestCase):
    def age(self) -> float:
        """Seconds since the first metric of payments-api."""
        [first] = query("time() - min_over_time(timestamp(payments_pending_age_seconds)[10m:1s])")
        return float(first["value"][1])

    def test_1_healthy_traffic_reaches_every_objective(self):
        for _ in range(20):
            self.assertEqual(pay(), 201)

        def all_measured():
            found = {r["metric"]["slo"]: float(r["value"][1]) for r in query("slo:error_ratio:rate5m")}
            return found if len(found) == 3 and "NaN" not in map(str, found.values()) else None

        measured = wait_for("a value for the three objectives", all_measured)
        self.assertEqual(
            set(measured), {"payments-api-availability", "payments-api-latency", "payment-queue-time"}
        )
        self.assertEqual(measured["payments-api-availability"], 0)
        for slo, ratio in measured.items():
            self.assertTrue(0 <= ratio <= 1, f"{slo} counts something twice: {ratio}")
        self.assertTrue(query('payments_pending_age_seconds{job="payments-api"}'))

    def test_2_the_logs_of_a_payment_come_from_both_services_and_share_one_trace(self):
        self.assertEqual(pay(), 201)

        def last_payment():
            created = logs('{service_name="payments-api"} |= "payment created"')
            for trace in {line["trace_id"] for line in created}:
                found = logs(f'{{service_name=~".+"}} | trace_id="{trace}"')
                if len(found) >= 3:
                    return found
            return None

        found = wait_for("a payment with its three log lines", last_payment, 30)
        self.assertEqual(
            {(line["service_name"], line["line"]) for line in found},
            {
                ("payments-api", "payment created"),
                ("authorizer", "payment authorized"),
                ("payments-api", "payment decided"),
            },
        )
        self.assertEqual(len({line["payment_id"] for line in found}), 1)
        self.assertEqual({line["detected_level"] for line in found}, {"info"})
        self.assertEqual({line["deployment_environment_name"] for line in found}, {"local"})

    def test_3_every_panel_of_the_dashboard_has_data(self):
        dashboard = get(f"{GRAFANA}/api/dashboards/uid/payments")["dashboard"]
        targets = [
            (panel["title"], target["expr"])
            for panel in dashboard["panels"]
            for target in panel.get("targets", [])
            if "expr" in target and panel["type"] != "logs"
        ]
        self.assertGreaterEqual(len(targets), 7)
        for title, expression in targets:
            for variable, value in {"$__rate_interval": "1m", "$__range": "5m"}.items():
                expression = expression.replace(variable, value)
            with self.subTest(panel=title):
                self.assertTrue(query(expression), expression)

    def test_4_without_the_collector_payments_go_on_and_no_log_is_lost(self):
        compose("stop", "collector")
        self.addCleanup(compose, "start", "collector")
        expected = set()
        for _ in range(3):
            status, payment = send_payment()
            self.assertEqual(status, 201)
            expected |= {(payment["id"], f"payment {step}") for step in ("created", "authorized", "decided")}
            time.sleep(1)  # one delivery for each line, because the first one after a cut is the one at risk
        compose("start", "collector")

        def missing():
            return expected - {(line.get("payment_id"), line["line"]) for line in logs('{service_name=~".+"} |= "payment "')}

        try:
            wait_for("every line of the three payments", lambda: not missing(), 30)
        except AssertionError as error:
            self.fail(f"{error}. Missing: {missing()}")

    def test_5_an_outage_sends_one_notification_that_leads_to_the_trace_and_the_logs(self):
        # A counter that starts with the process hides this problem while the process is new.
        wait_for("payments-api running for longer than the window", lambda: self.age() > 45)
        compose("stop", "db")
        self.addCleanup(compose, "start", "db")
        failures = [pay() for _ in range(10)]
        self.assertTrue(all(status >= 500 for status in failures), failures)

        errors = 'http_server_request_duration_seconds_count{http_response_status_code="500"}'
        wait_for("the first errors in a short window", lambda: query(f"sum(rate({errors}[30s])) > 0"), 25)

        def groups():
            return get(f"{ALERTMANAGER}/api/v2/alerts/groups", inhibited="false", silenced="false")

        wait_for("an alert", groups)
        time.sleep(15)  # enough for any other alert of the same failure to arrive
        found = groups()
        names = [a["labels"]["alertname"] for g in found for a in g["alerts"]]
        self.assertEqual(names, ["ErrorBudgetBurn"])
        [alert] = found[0]["alerts"]
        self.assertEqual(alert["labels"]["slo"], "payments-api-availability")

        runbook = alert["annotations"]["runbook"].split("/blob/main/")[1]
        self.assertTrue((ROOT / runbook).is_file(), f"{runbook} does not exist")
        self.assertEqual(alert["annotations"]["dashboard"], "http://localhost:3000/d/payments")

        # The same query as the "Recent errors" panel
        traces = wait_for(
            "a trace with the error",
            lambda: get(
                f"{GRAFANA}/api/datasources/proxy/uid/tempo/api/search",
                q='{resource.service.name="payments-api" && status=error}',
            ).get("traces"),
        )
        trace = json.dumps(
            get(f"{GRAFANA}/api/datasources/proxy/uid/tempo/api/traces/{traces[0]['traceID']}")
        )
        self.assertIn("exception", trace, "the trace must show what went wrong")

        # The same query as the logs panel
        [panel] = [p for p in get(f"{GRAFANA}/api/dashboards/uid/payments")["dashboard"]["panels"] if p["type"] == "logs"]
        lines = wait_for("a log line with the error", lambda: logs(panel["targets"][0]["expr"]))
        failed = [line for line in lines if line["line"] == "request failed"]
        self.assertTrue(failed, lines)
        self.assertTrue(failed[0]["error"], "the log must say what went wrong")
        self.assertRegex(failed[0]["trace_id"], "^[0-9a-f]{32}$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
