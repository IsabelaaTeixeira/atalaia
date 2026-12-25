"""End-to-end test: payments go through both services running in local/compose.yaml.

Uses only the standard library. Run it with `make services-test`.
"""

import json
import subprocess
import time
import unittest
import urllib.error
import urllib.request
import uuid

API = "http://127.0.0.1:8080"
COMPOSE = ["docker", "compose", "-f", "local/compose.yaml"]


def request(method: str, path: str, body: dict | None = None, key: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"} | ({"Idempotency-Key": key} if key else {})
    data = json.dumps(body).encode() if body else None
    call = urllib.request.Request(API + path, data, headers, method=method)
    try:
        with urllib.request.urlopen(call, timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        with error:
            text = error.read()
            return error.code, json.loads(text) if text.startswith(b"{") else {}


def pay(amount_cents: int, key: str | None = None) -> tuple[int, dict]:
    body = {"amount_cents": amount_cents, "currency": "BRL", "payer_id": "payer-1", "merchant_id": "merchant-1"}
    return request("POST", "/v1/payments", body, key or str(uuid.uuid4()))


def eventually(check, seconds: float = 20):
    """Repeat the check until it returns something, or fail after the deadline."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.2)
    raise AssertionError(f"nothing after {seconds} s")


def decided(payment_id: str) -> dict | None:
    _, payment = request("GET", f"/v1/payments/{payment_id}")
    return payment if payment["status"] != "pending" else None


def compose(*args: str) -> str:
    return subprocess.run([*COMPOSE, *args], check=True, capture_output=True, text=True).stdout


def log_lines(service: str) -> list[dict]:
    lines = compose("logs", "--no-log-prefix", "--no-color", service).splitlines()
    return [json.loads(line) for line in lines if line.startswith("{")]


class PaymentFlow(unittest.TestCase):
    def test_ordinary_payment_is_approved(self):
        code, payment = pay(1990)
        self.assertEqual((code, payment["status"]), (201, "pending"))
        self.assertEqual(eventually(lambda: decided(payment["id"]))["status"], "approved")

    def test_payment_over_the_limit_is_declined(self):
        _, payment = pay(500_001)
        result = eventually(lambda: decided(payment["id"]))
        self.assertEqual((result["status"], result["reason"]), ("declined", "limit_exceeded"))

    def test_retry_does_not_charge_twice(self):
        key = str(uuid.uuid4())
        first, second = pay(1990, key), pay(1990, key)
        self.assertEqual((first[0], second[0]), (201, 200))
        self.assertEqual(first[1]["id"], second[1]["id"])

    def test_decisions_cannot_be_sent_from_outside(self):
        _, payment = pay(500_001)
        code, _ = request("PUT", f"/internal/v1/payments/{payment['id']}/decision", {"status": "approved"})
        self.assertEqual(code, 404)

    def test_one_trace_covers_both_services(self):
        _, payment = pay(1990)
        eventually(lambda: decided(payment["id"]))

        def trace_of(service: str, message: str) -> str | None:
            found = (x for x in log_lines(service) if x["msg"] == message and x["payment_id"] == payment["id"])
            return next((x["trace_id"] for x in found), None)

        created = eventually(lambda: trace_of("payments-api", "payment created"))
        self.assertEqual(eventually(lambda: trace_of("authorizer", "payment authorized")), created)

        def exported() -> bool:
            # Each resource block of the collector starts with "ResourceSpans" and names one service.
            blocks = compose("logs", "--no-log-prefix", "collector").split("ResourceSpans #")
            services = {s for s in ("payments-api", "authorizer") for b in blocks if created in b and f"Str({s})" in b}
            return services == {"payments-api", "authorizer"}

        eventually(exported)

    def test_payments_are_accepted_while_the_queue_is_down(self):
        compose("stop", "-t", "1", "sqs")
        try:
            code, payment = pay(1990)
            self.assertEqual((code, payment["status"]), (201, "pending"))
        finally:
            compose("start", "sqs")
        self.assertEqual(eventually(lambda: decided(payment["id"]), 60)["status"], "approved")


if __name__ == "__main__":
    unittest.main(verbosity=2)
