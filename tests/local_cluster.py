"""Checks the local cluster created by `make local`.

Uses only the standard library and kubectl. Run it with `make local-test`.
"""

import contextlib
import json
import subprocess
import time
import unittest
import urllib.request
import uuid
from collections.abc import Iterator

KUBECTL = ["kubectl", "--context", "k3d-atalaia"]


def kubectl(*args: str) -> str:
    return subprocess.run([*KUBECTL, *args], check=True, capture_output=True, text=True, timeout=60).stdout


def eventually(check, seconds: float):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.5)
    raise AssertionError(f"nothing after {seconds} s")


@contextlib.contextmanager
def forward(service: str, port: int) -> Iterator[str]:
    """Open a temporary path to a service on a free local port."""
    command = [*KUBECTL, "port-forward", "-n", "payments-dev", f"service/{service}", f":{port}"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        try:
            # Example: "Forwarding from 127.0.0.1:41233 -> 8080"
            yield f"http://127.0.0.1:{process.stdout.readline().split(' -> ')[0].rsplit(':', 1)[1]}"
        finally:
            process.terminate()


class LocalCluster(unittest.TestCase):
    def test_everything_matches_git(self):
        def pending() -> list[str]:
            apps = json.loads(kubectl("get", "applications", "-n", "argocd", "-o", "json"))["items"]
            return [
                app["metadata"]["name"] for app in apps
                if app["status"]["sync"]["status"] != "Synced" or app["status"]["health"]["status"] != "Healthy"
            ]

        try:
            eventually(lambda: not pending(), 60)
        except AssertionError:
            self.fail(f"not synced or not healthy: {pending()}")

    def test_payment_is_approved(self):
        body = {"amount_cents": 1, "currency": "BRL", "payer_id": "payer-1", "merchant_id": "merchant-1"}
        with forward("payments-api", 8080) as api:
            call = urllib.request.Request(
                f"{api}/v1/payments", json.dumps(body).encode(), {"Idempotency-Key": str(uuid.uuid4())}
            )
            with urllib.request.urlopen(call, timeout=5) as response:
                payment = json.load(response)

            def status() -> str:
                with urllib.request.urlopen(f"{api}/v1/payments/{payment['id']}", timeout=5) as response:
                    return json.load(response)["status"]

            eventually(lambda: status() == "approved", 30)

    def test_manual_change_is_undone(self):
        def replicas() -> str:
            return kubectl("get", "deployment/authorizer", "-n", "payments-dev", "-o", "jsonpath={.spec.replicas}")

        kubectl("scale", "deployment/authorizer", "-n", "payments-dev", "--replicas=3")
        start = time.monotonic()
        eventually(lambda: replicas() == "1", 60)
        print(f"undone in {time.monotonic() - start:.1f} s", end=" ", flush=True)

    def test_team_cannot_run_a_privileged_pod(self):
        result = subprocess.run(
            [*KUBECTL, "run", "intruder", "-n", "payments-dev", "--image=busybox", "--privileged", "--dry-run=server"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("violates PodSecurity", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
