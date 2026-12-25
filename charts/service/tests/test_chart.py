"""Renders the chart with `helm template` and checks the result.

Run it with `make chart-test`. Needs helm and PyYAML.
"""

import copy
import json
import pathlib
import subprocess
import unittest

import yaml

CHART = pathlib.Path(__file__).parent.parent
API = {
    "team": "payments",
    "image": {"repository": "ghcr.io/example/api", "tag": "abc123"},
    "ports": {"public": 8080, "internal": 8081},
    "probes": {"liveness": "/livez", "readiness": "/readyz"},
}
WORKER = {
    "team": "payments",
    "image": {"repository": "ghcr.io/example/worker", "tag": "abc123"},
    "ports": {"internal": 8081},
    "probes": {"liveness": "/livez"},
}


def merge(base: dict, changes: dict) -> dict:
    result = copy.deepcopy(base)
    for key, value in changes.items():
        both = isinstance(value, dict) and isinstance(result.get(key), dict)
        result[key] = merge(result[key], value) if both else value
    return result


def helm(values: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["helm", "template", "api", str(CHART), "--namespace", "payments-dev", "--values", "-"],
        input=json.dumps(values), capture_output=True, text=True,
    )


def render(values: dict) -> dict[str, dict]:
    result = helm(values)
    if result.returncode:
        raise AssertionError(result.stderr)
    return {doc["kind"]: doc for doc in yaml.safe_load_all(result.stdout) if doc}


def pod(manifests: dict) -> dict:
    return manifests["Deployment"]["spec"]["template"]["spec"]


def container(manifests: dict) -> dict:
    [only] = pod(manifests)["containers"]
    return only


class Defaults(unittest.TestCase):
    def setUp(self):
        self.api = render(API)

    def test_only_the_basic_resources_are_created(self):
        self.assertEqual(set(self.api), {"Deployment", "Service", "ServiceAccount", "NetworkPolicy"})

    def test_image_is_fixed_by_tag(self):
        self.assertEqual(container(self.api)["image"], "ghcr.io/example/api:abc123")

    def test_every_resource_names_its_team(self):
        for kind, manifest in self.api.items():
            with self.subTest(kind):
                self.assertEqual(manifest["metadata"]["labels"]["atalaia/team"], "payments")
        labels = self.api["Deployment"]["spec"]["template"]["metadata"]["labels"]
        self.assertEqual(labels["atalaia/team"], "payments")

    def test_selector_ignores_what_changes_between_versions(self):
        selector = self.api["Deployment"]["spec"]["selector"]["matchLabels"]
        self.assertEqual(selector, {"app.kubernetes.io/name": "api", "app.kubernetes.io/instance": "api"})
        self.assertEqual(self.api["Service"]["spec"]["selector"], selector)

    def test_container_runs_without_privileges(self):
        self.assertTrue(pod(self.api)["securityContext"]["runAsNonRoot"])
        self.assertEqual(pod(self.api)["securityContext"]["seccompProfile"], {"type": "RuntimeDefault"})
        security = container(self.api)["securityContext"]
        self.assertEqual(security["capabilities"], {"drop": ["ALL"]})
        self.assertFalse(security["allowPrivilegeEscalation"])
        self.assertTrue(security["readOnlyRootFilesystem"])

    def test_pod_cannot_talk_to_the_cluster_api(self):
        self.assertFalse(pod(self.api)["automountServiceAccountToken"])

    def test_requests_and_memory_limit_are_always_set(self):
        resources = container(self.api)["resources"]
        self.assertEqual(set(resources["requests"]), {"cpu", "memory"})
        self.assertIn("memory", resources["limits"])

    def test_updates_never_reduce_capacity(self):
        self.assertEqual(
            self.api["Deployment"]["spec"]["strategy"]["rollingUpdate"], {"maxSurge": 1, "maxUnavailable": 0}
        )


class Ports(unittest.TestCase):
    def test_probes_use_the_internal_port(self):
        api = container(render(API))
        self.assertEqual(api["livenessProbe"]["httpGet"], {"path": "/livez", "port": "internal"})
        self.assertEqual(api["readinessProbe"]["httpGet"], {"path": "/readyz", "port": "internal"})

    def test_worker_has_no_readiness_probe_unless_asked(self):
        self.assertNotIn("readinessProbe", container(render(WORKER)))

    def test_service_exposes_the_declared_ports(self):
        ports = {p["name"]: p["port"] for p in render(API)["Service"]["spec"]["ports"]}
        self.assertEqual(ports, {"public": 8080, "internal": 8081})
        self.assertEqual([p["name"] for p in render(WORKER)["Service"]["spec"]["ports"]], ["internal"])


class Environment(unittest.TestCase):
    def test_plain_and_secret_variables(self):
        values = merge(API, {
            "env": {"LOG": "info", "LIMIT": "5"},
            "secretEnv": {"DATABASE_URL": {"name": "db-app", "key": "uri"}},
        })
        self.assertEqual(container(render(values))["env"], [
            {"name": "LIMIT", "value": "5"},
            {"name": "LOG", "value": "info"},
            {"name": "DATABASE_URL", "valueFrom": {"secretKeyRef": {"name": "db-app", "key": "uri"}}},
        ])

    def test_telemetry_is_off_without_an_endpoint(self):
        self.assertNotIn("env", container(render(API)))

    def test_telemetry_settings_come_from_the_platform(self):
        values = merge(API, {"telemetry": {"endpoint": "http://collector:4318", "environment": "dev"}})
        self.assertEqual(container(render(values))["env"], [
            {"name": "OTEL_EXPORTER_OTLP_ENDPOINT", "value": "http://collector:4318"},
            {"name": "OTEL_RESOURCE_ATTRIBUTES", "value": "deployment.environment.name=dev"},
            {"name": "OTEL_GO_X_PER_SERIES_START_TIMESTAMPS", "value": "true"},
        ])


class Scaling(unittest.TestCase):
    def test_fixed_replicas(self):
        rendered = render(merge(API, {"replicas": 3}))
        self.assertEqual(rendered["Deployment"]["spec"]["replicas"], 3)
        self.assertNotIn("HorizontalPodAutoscaler", rendered)

    def test_more_than_one_replica_survives_node_maintenance(self):
        rendered = render(merge(API, {"replicas": 2}))
        self.assertEqual(rendered["PodDisruptionBudget"]["spec"]["maxUnavailable"], 1)
        spread = {c["topologyKey"] for c in pod(rendered)["topologySpreadConstraints"]}
        self.assertEqual(spread, {"topology.kubernetes.io/zone", "kubernetes.io/hostname"})

    def test_autoscaling_owns_the_replica_count(self):
        rendered = render(merge(API, {"autoscaling": {"enabled": True, "min": 2, "max": 6, "cpuPercent": 70}}))
        # If the Deployment also set replicas, Argo CD and the autoscaler would undo each other.
        self.assertNotIn("replicas", rendered["Deployment"]["spec"])
        scaler = rendered["HorizontalPodAutoscaler"]["spec"]
        self.assertEqual((scaler["minReplicas"], scaler["maxReplicas"]), (2, 6))
        self.assertEqual(scaler["metrics"][0]["resource"]["target"]["averageUtilization"], 70)
        self.assertIn("PodDisruptionBudget", rendered)


class Route(unittest.TestCase):
    def test_route_sends_traffic_to_the_public_port_only(self):
        rendered = render(merge(API, {"route": {"enabled": True, "host": "api.example.com"}}))["HTTPRoute"]
        self.assertEqual(rendered["spec"]["hostnames"], ["api.example.com"])
        self.assertEqual(rendered["spec"]["rules"][0]["backendRefs"], [{"name": "api", "port": 8080}])

    def test_route_needs_a_public_port(self):
        result = helm(merge(WORKER, {"route": {"enabled": True, "host": "api.example.com"}}))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ports.public", result.stderr)


class Migration(unittest.TestCase):
    def test_migration_runs_before_the_new_version(self):
        values = merge(API, {"migration": {"args": ["migrate"]}, "secretEnv": {"DB": {"name": "s", "key": "k"}}})
        job = render(values)["Job"]
        self.assertEqual(job["metadata"]["annotations"]["helm.sh/hook"], "pre-install,pre-upgrade")
        [step] = job["spec"]["template"]["spec"]["containers"]
        self.assertEqual((step["image"], step["args"]), ("ghcr.io/example/api:abc123", ["migrate"]))
        self.assertEqual(step["env"][0]["name"], "DB")
        self.assertEqual(step["securityContext"]["capabilities"], {"drop": ["ALL"]})
        # The hook runs before the chart's own ServiceAccount exists.
        self.assertNotIn("serviceAccountName", job["spec"]["template"]["spec"])


class Network(unittest.TestCase):
    def policy(self, changes: dict) -> dict:
        return render(merge(API, changes))["NetworkPolicy"]["spec"]

    def test_nothing_is_reachable_unless_declared(self):
        spec = self.policy({})
        self.assertEqual(sorted(spec["policyTypes"]), ["Egress", "Ingress"])
        self.assertEqual(spec["ingress"], [])
        self.assertEqual(spec["podSelector"]["matchLabels"], {"app.kubernetes.io/name": "api"})

    def test_only_name_resolution_leaves_by_default(self):
        [dns] = self.policy({})["egress"]
        self.assertEqual({(p["protocol"], p["port"]) for p in dns["ports"]}, {("UDP", 53), ("TCP", 53)})
        self.assertEqual(
            dns["to"][0]["namespaceSelector"]["matchLabels"], {"kubernetes.io/metadata.name": "kube-system"}
        )

    def test_the_gateway_reaches_only_the_public_port(self):
        [rule] = self.policy({"route": {"enabled": True, "host": "api.example"}})["ingress"]
        self.assertEqual(rule["ports"], [{"protocol": "TCP", "port": "public"}])
        self.assertEqual(
            rule["from"], [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "gateway"}}}]
        )

    def test_declared_services_reach_only_the_internal_port(self):
        [rule] = self.policy({"network": {"allowFrom": ["worker"]}})["ingress"]
        self.assertEqual(rule["ports"], [{"protocol": "TCP", "port": "internal"}])
        self.assertEqual(
            rule["from"], [{"podSelector": {"matchLabels": {"app.kubernetes.io/name": "worker"}}}]
        )

    def test_connections_out(self):
        _, database, collector = self.policy({"network": {"connectTo": [
            {"labels": {"cnpg.io/cluster": "db"}, "port": 5432},
            {"labels": {"app": "collector"}, "namespace": "monitoring", "port": 4318},
        ]}})["egress"]
        self.assertEqual(database, {
            "to": [{"podSelector": {"matchLabels": {"cnpg.io/cluster": "db"}}}],
            "ports": [{"protocol": "TCP", "port": 5432}],
        })
        self.assertEqual(collector["to"], [{
            "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}},
            "podSelector": {"matchLabels": {"app": "collector"}},
        }])

    def test_the_migration_has_its_own_policy_created_before_it(self):
        values = merge(API, {
            "migration": {"args": ["migrate"]},
            "network": {"allowFrom": ["worker"], "connectTo": [{"labels": {"app": "db"}, "port": 5432}]},
        })
        rendered = [doc for doc in yaml.safe_load_all(helm(values).stdout) if doc]
        [policy] = [d for d in rendered if d["metadata"]["name"] == "api-migration" and d["kind"] == "NetworkPolicy"]
        [job] = [d for d in rendered if d["kind"] == "Job"]
        self.assertEqual(policy["metadata"]["annotations"]["helm.sh/hook"], job["metadata"]["annotations"]["helm.sh/hook"])
        self.assertLess(int(policy["metadata"]["annotations"]["helm.sh/hook-weight"]), 0)
        self.assertNotIn("ingress", policy["spec"])
        self.assertEqual(len(policy["spec"]["egress"]), 2)
        selected, labels = policy["spec"]["podSelector"]["matchLabels"], job["spec"]["template"]["metadata"]["labels"]
        self.assertEqual({k: labels.get(k) for k in selected}, selected)

    def test_the_service_never_sends_requests_to_the_migration(self):
        rendered = render(merge(API, {"migration": {"args": ["migrate"]}}))
        selector = rendered["Service"]["spec"]["selector"]
        labels = rendered["Job"]["spec"]["template"]["metadata"]["labels"]
        self.assertNotEqual({k: labels.get(k) for k in selector}, selector)


class Validation(unittest.TestCase):
    def test_mistakes_are_refused(self):
        cases = {
            "no team": {"team": ""},
            "no tag": {"image": {"tag": ""}},
            "moving tag": {"image": {"tag": "latest"}},
            "unknown option": {"replica": 2},
            "no replicas": {"replicas": 0},
            "number as text variable": {"env": {"LIMIT": 5}},
            "telemetry without environment": {"telemetry": {"endpoint": "http://collector:4318"}},
            "telemetry without scheme": {"telemetry": {"endpoint": "collector:4318", "environment": "dev"}},
            "connection to everything": {"network": {"connectTo": [{"labels": {}, "port": 5432}]}},
            "autoscaling upside down": {"autoscaling": {"enabled": True, "min": 5, "max": 2}},
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.assertNotEqual(helm(merge(API, change)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
