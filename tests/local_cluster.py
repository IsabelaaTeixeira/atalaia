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


# Prints the addresses that accept a connection. Waits first, until the rules know this pod.
PROBE = """
import socket, sys, time
time.sleep(3)
for address in sys.argv[1:]:
    host, port = address.split(":")
    try:
        socket.create_connection((host, int(port)), 2).close()
        print(address)
    except OSError:
        pass
"""


def pod(name: str, image: str = "", labels: dict | None = None, command: list[str] | None = None) -> dict:
    """A pod that follows every rule, except for what the test changes."""
    path = "jsonpath={.spec.template.spec.containers[0].image}"
    return {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {
            "name": name,
            "namespace": "payments-dev",
            "labels": {"atalaia/team": "payments"} if labels is None else labels,
        },
        "spec": {
            "restartPolicy": "Never",
            "automountServiceAccountToken": False,
            "securityContext": {
                "runAsNonRoot": True, "runAsUser": 65532, "seccompProfile": {"type": "RuntimeDefault"},
            },
            "containers": [{
                "name": "main",
                "image": image or kubectl("get", "deployment/authorizer", "-n", "payments-dev", "-o", path),
                "command": command or ["true"],
                "resources": {"limits": {"memory": "64Mi"}},
                "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
            }],
        },
    }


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


def not_ready() -> list[str]:
    """Applications that are missing, or that do not match Git and work yet."""
    found = json.loads(kubectl("get", "applications", "-n", "argocd", "-o", "json"))["items"]
    status = {app["metadata"]["name"]: app.get("status", {}) for app in found}
    # The first application creates the others little by little, and each starts without a status.
    names = status.keys() | {"authorizer-dev", "payments-api-dev", "policies"}
    return sorted(
        name for name in names
        if status.get(name, {}).get("sync", {}).get("status") != "Synced"
        or status[name].get("health", {}).get("status") != "Healthy"
    )


class LocalCluster(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            eventually(lambda: not not_ready(), 420)  # the first installation takes minutes
        except AssertionError:
            raise AssertionError(f"not synced or not healthy: {not_ready()}") from None

    def test_everything_matches_git(self):
        self.assertEqual(not_ready(), [])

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

    def test_unknown_image_is_refused(self):
        self.assertIn("Image not allowed: nginx:1.31", self.refusal(pod("intruder", image="nginx:1.31")))

    def test_unsigned_image_is_refused(self):
        # One of ours, published before the pipeline started to sign
        old = "ghcr.io/isabelaateixeira/atalaia-authorizer:efe2dc06b4e1042395b1f239db7692f7ac1a3662"
        self.assertIn("was not signed by the shared pipeline", self.refusal(pod("intruder", image=old)))

    def test_pod_without_its_team_is_refused(self):
        self.assertIn("atalaia/team is required", self.refusal(pod("intruder", labels={})))
        self.assertIn("atalaia/team is required", self.refusal(pod("intruder", labels={"atalaia/team": "fraud"})))

    def refusal(self, manifest: dict) -> str:
        result = subprocess.run(
            [*KUBECTL, "create", "--dry-run=server", "-f", "-"],
            input=json.dumps(manifest), capture_output=True, text=True, timeout=60,
        )
        self.assertNotEqual(result.returncode, 0, "the pod was accepted")
        return result.stderr

    def test_only_declared_connections_work(self):
        everything = {
            "payments-api:8080", "payments-api:8081", "payments-db-rw:5432", "payments-queue:9324", "1.1.1.1:443",
        }
        # The second pod proves that the first is blocked by the rules, not by a broken network.
        expected = {"stranger": set(), "authorizer": {"payments-api:8081", "payments-queue:9324"}}
        for name, reachable in expected.items():
            with self.subTest(name):
                labels = {"atalaia/team": "payments"} | (
                    {"app.kubernetes.io/name": "authorizer"} if name == "authorizer" else {}
                )
                probe = pod(f"probe-{name}", labels=labels, command=["python", "-c", PROBE, *sorted(everything)])
                subprocess.run(
                    [*KUBECTL, "create", "-f", "-"], input=json.dumps(probe), check=True, capture_output=True, text=True,
                )
                self.addCleanup(kubectl, "delete", "pod", f"probe-{name}", "-n", "payments-dev", "--wait=false")
                kubectl(
                    "wait", f"pod/probe-{name}", "-n", "payments-dev", "--timeout=50s",
                    "--for=jsonpath={.status.phase}=Succeeded",
                )
                self.assertEqual(set(kubectl("logs", f"probe-{name}", "-n", "payments-dev").split()), reachable)


if __name__ == "__main__":
    unittest.main(verbosity=2)
