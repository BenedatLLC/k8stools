"""The built-in fixture (what `--mock` serves) must describe a cluster that could exist.

It is hand-maintained, not a raw capture, so nothing but these tests keeps its
parts agreeing with each other. An agent tested against contradictory mock data
learns to reason about a cluster that cannot exist - the ad pod used to run its
previous revision's image, log a 2-minute run for an instance whose status said
2 seconds, claim more restarts than its age allowed at the backoff cap, and
print log timestamps 14 months older than the capture.
(`test_replicaset_tool.TestMockConsistency` covers the replica sets.)
"""

import datetime
import json
import re

import pytest

from k8stools import k8s_tools
from k8stools.mock_state import BUILTIN_STATE_FILE, MockState

_TS = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z", re.M)


@pytest.fixture(scope="module")
def state():
    return MockState.from_builtin(frozen=True)


def _log_times(text):
    return [datetime.datetime.strptime(whole, "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=datetime.timezone.utc)
            + datetime.timedelta(microseconds=int((frac or "0")[:6].ljust(6, "0")))
            for whole, frac in _TS.findall(text)]


def _owned_images(state, pod):
    kind, _, name = pod.owner.partition("/")
    if kind == "ReplicaSet":
        [rs] = [r for r in state.get_replicaset_summaries(pod.namespace) if r.name == name]
        return rs.images
    if kind == "DaemonSet":
        [ds] = [d for d in state.get_daemonset_summaries(pod.namespace) if d.name == name]
        return ds.images
    if kind == "Job":
        [job] = [j for j in state.get_job_summaries(pod.namespace) if j.name == name]
        return [c.image for c in job.containers]
    if kind == "StatefulSet":
        # StatefulSetSummary carries no images; it has to exist, though.
        assert name in {s.name for s in state.get_statefulset_summaries(pod.namespace)}
        return None
    pytest.fail(f"{pod.name}: no check for owner kind {kind}")


def test_every_owner_is_in_the_fixture_and_runs_the_pods_images(state):
    owned = [p for p in state.get_pod_summaries() if p.owner]
    assert {p.owner.partition("/")[0] for p in owned} >= {"ReplicaSet", "DaemonSet", "Job"}
    for pod in owned:
        images = [s.image for s in state.get_pod_container_statuses(pod.name, pod.namespace).containers]
        if pod.unscheduled:  # no node, so no containers yet: its spec names the images
            images = [c["image"] for c in state.get_pod_spec(pod.name, pod.namespace)["containers"]]
        expected = _owned_images(state, pod)
        assert expected is None or images == expected, pod.name


def _ready_pods(state, namespace, owner):
    return sum(p.ready_containers == p.total_containers
               for p in state.get_pod_summaries(namespace) if p.owner == owner)


def test_every_workload_has_its_pods(state):
    for deployment in state.get_deployment_summaries():
        # Mid-rollout (checkout), the old replica set's pods are the ready ones.
        owned = state.get_replicaset_summaries(deployment.namespace, deployment=deployment.name)
        for rs in owned:
            owner = f"ReplicaSet/{rs.name}"
            assert len([p for p in state.get_pod_summaries(deployment.namespace)
                        if p.owner == owner]) == rs.current_replicas, rs.name
            assert _ready_pods(state, deployment.namespace, owner) == rs.ready_replicas, rs.name
        assert sum(rs.ready_replicas for rs in owned) == deployment.ready_replicas, deployment.name
    for sts in state.get_statefulset_summaries():
        assert _ready_pods(state, sts.namespace, f"StatefulSet/{sts.name}") == \
            sts.ready_replicas, sts.name
    pods = {(p.namespace, p.name) for p in state.get_pod_summaries()}
    for pvc in state.get_pvc_summaries():
        assert all((pvc.namespace, name) in pods for name in pvc.mounted_by), pvc.name


def test_spec_and_status_name_the_same_containers(state):
    for pod in state.get_pod_summaries():
        spec = [c["name"] for c in state.get_pod_spec(pod.name, pod.namespace)["containers"]]
        statuses = [s.container_name
                    for s in state.get_pod_container_statuses(pod.name, pod.namespace).containers]
        if pod.unscheduled:  # the kubelet reports a pod's containers once it has a node
            statuses = spec if statuses == [] and pod.node is None else None
        assert spec == statuses and len(spec) == pod.total_containers, pod.name


def test_each_pods_phase_agrees_with_its_containers(state):
    """Pending: no node, or no container started. Succeeded: every container
    exited 0. Running: a node, and a container running (#48)."""
    for pod in state.get_pod_summaries():
        states = [s.state for s in
                  state.get_pod_container_statuses(pod.name, pod.namespace).containers]
        if pod.phase == "Pending":
            assert pod.node is None or not any(
                isinstance(s, k8s_tools.ContainerStateRunning) for s in states), pod.name
        elif pod.phase == "Succeeded":
            assert states and all(isinstance(s, k8s_tools.ContainerStateTerminated)
                                  and s.exit_code == 0 for s in states), pod.name
        else:
            assert pod.phase == "Running" and pod.node, pod.name
            assert any(isinstance(s, k8s_tools.ContainerStateRunning) for s in states), pod.name


def test_every_pod_with_init_containers_reports_them(state):
    """#24: answers said "no init containers" when the pod had one."""
    reported = 0
    for pod in state.get_pod_summaries():
        spec = state.get_pod_spec(pod.name, pod.namespace).get("init_containers") or []
        statuses = state.get_pod_container_statuses(pod.name, pod.namespace)
        assert statuses.init_containers is not None, pod.name  # recorded, even if none
        assert [c["name"] for c in spec] == [s.container_name for s in statuses.init_containers]
        reported += len(spec)
    assert reported  # the fixture shows the case


def test_services_select_pods_and_statefulsets_have_theirs(state):
    labels = {(p["summary"]["namespace"], p["summary"]["name"]): p["labels"]
              for p in json.loads(BUILTIN_STATE_FILE.read_text())["pods"]}
    for svc in state.get_service_summaries():
        assert svc.selector, svc.name
        assert any(ns == svc.namespace and svc.selector.items() <= pod_labels.items()
                   for (ns, _), pod_labels in labels.items()), svc.name
    services = {(s.namespace, s.name) for s in state.get_service_summaries()}
    for sts in state.get_statefulset_summaries():
        assert (sts.namespace, sts.service_name) in services, sts.name


def test_daemonset_counts_match_its_pods(state):
    for ds in state.get_daemonset_summaries():
        pods = [p for p in state.get_pod_summaries(ds.namespace)
                if p.owner == f"DaemonSet/{ds.name}"]
        assert len(pods) == ds.current_number_scheduled
        assert sum(p.ready_containers == p.total_containers for p in pods) == ds.number_ready


def test_nothing_is_older_than_its_namespace(state):
    namespaces = {n.name: n.age for n in state.get_namespaces()}
    resources = [*state.get_pod_summaries(), *state.get_deployment_summaries(),
                 *state.get_replicaset_summaries(), *state.get_service_summaries(),
                 *state.get_configmap_summaries(), *state.get_statefulset_summaries(),
                 *state.get_daemonset_summaries(), *state.get_cronjob_summaries(),
                 *state.get_job_summaries(), *state.get_pvc_summaries()]
    for r in resources:
        assert r.age <= namespaces[r.namespace], f"{type(r).__name__} {r.name}"


def test_node_conditions_have_times_and_none_predates_the_node(state):
    [node] = state.get_node_summaries()
    assert set(node.conditions_since) == set(node.conditions) and node.conditions
    assert all(since <= node.age for since in node.conditions_since.values())


def test_last_restart_is_the_latest_termination(state):
    for pod in state.get_pod_summaries():
        finished = [s.last_state.finished_at
                    for s in state.get_pod_container_statuses(pod.name, pod.namespace).containers
                    if s.last_state is not None and s.last_state.state_name == "Terminated"]
        if not finished:
            assert pod.last_restart is None, pod.name
        else:
            assert pod.last_restart == state.get_cluster_info().captured_at - max(finished)


def test_logs_fall_inside_the_instance_that_wrote_them(state):
    """Including the CrashLoopBackOff case: with no running instance, the
    kubelet serves the last terminated one for previous=False too."""
    now = state.get_cluster_info().captured_at
    checked = reclaimed = 0
    for pod in state.get_pod_summaries():
        for s in state.get_pod_container_statuses(pod.name, pod.namespace).containers:
            for previous in (False, True):
                instance = s.last_state if previous or s.state.state_name == "Waiting" \
                    else s.state
                if instance is None:
                    continue  # no previous instance: the call raises, as live
                try:
                    text = state.get_logs_for_pod_and_container(
                        pod.name, pod.namespace, s.container_name, previous=previous)
                except k8s_tools.K8sLogReclaimed:
                    reclaimed += 1  # no log exists for that instance (#24)
                    continue
                if not text:
                    continue
                times = _log_times(text)
                end = getattr(instance, "finished_at", None) or now
                assert times == sorted(times), (pod.name, previous)
                assert instance.started_at <= times[0] and times[-1] <= end, \
                    (pod.name, s.container_name, previous)
                checked += 1
    assert checked >= 6
    assert reclaimed == 1  # accounting's previous instance: the fixture shows the case


def test_restart_count_fits_the_pods_age(state):
    """Kubernetes caps the crash-loop backoff at 5 minutes, so each restart
    costs at least the instance's run time plus (after the first few) 300s.
    Agents divide restarts by age to get a rate; it has to be possible."""
    for pod in state.get_pod_summaries():
        for s in state.get_pod_container_statuses(pod.name, pod.namespace).containers:
            if s.last_state is None or s.last_state.ran_for is None:
                continue
            cycle = s.last_state.ran_for + datetime.timedelta(minutes=5)
            assert s.restart_count <= pod.age / cycle + 6, pod.name


def test_event_windows_are_ordered(state):
    for e in state.get_events():
        assert e.count is not None and e.count >= 1
        assert e.first_seen >= e.last_seen


def test_every_workload_has_a_history_that_agrees_with_it(state):
    """Deployment histories mirror their replica sets; a StatefulSet's or
    DaemonSet's current ControllerRevision is the one its pods carry as
    controller-revision-hash; config references exist with consistent ages."""
    raw = json.loads(BUILTIN_STATE_FILE.read_text())
    labels = {p["summary"]["name"]: p["labels"] for p in raw["pods"]}
    configmaps = {(c.namespace, c.name): c for c in state.get_configmap_summaries()}
    workloads = [("Deployment", w) for w in state.get_deployment_summaries()] + \
        [("StatefulSet", w) for w in state.get_statefulset_summaries()] + \
        [("DaemonSet", w) for w in state.get_daemonset_summaries()]
    for kind, w in workloads:
        h = state.get_workload_history(w.name, w.namespace, kind)
        assert h.complete and h.revisions, f"{kind}/{w.name}"
        assert [r.current for r in h.revisions] == [True] + [False] * (len(h.revisions) - 1)
        assert all(r.age <= w.age for r in h.revisions), f"{kind}/{w.name}"
        if kind == "Deployment":
            owned = state.get_replicaset_summaries(w.namespace, deployment=w.name)
            assert [(r.source, r.revision, r.images, r.age) for r in h.revisions] == \
                [(f"ReplicaSet/{rs.name}", rs.revision, rs.images, rs.age)
                 for rs in reversed(owned)]
        else:
            current = h.revisions[0].source.split("/", 1)[1]
            pods = [p for p in state.get_pod_summaries(w.namespace)
                    if p.owner == f"{kind}/{w.name}"]
            assert pods and all(labels[p.name]["controller-revision-hash"].endswith(
                current.rsplit("-", 1)[1]) for p in pods), f"{kind}/{w.name}"
        if kind == "DaemonSet":
            assert h.revisions[0].images == w.images
        for ref in h.config:
            if ref.kind == "ConfigMap":
                cm = configmaps.get((w.namespace, ref.name))
                assert ref.exists == (cm is not None), ref.name
                if cm is not None:
                    assert ref.age == cm.age and ref.last_written <= ref.age


def test_every_hpa_scales_a_workload_that_agrees_with_it(state):
    """Its target exists with the replicas it reports, and a utilization
    target has CPU requests to be a percentage of."""
    deployments = {(d.namespace, d.name): d for d in state.get_deployment_summaries()}
    hpas = state.get_hpa_summaries()
    assert hpas
    for h in hpas:
        kind, _, name = h.scale_target.partition("/")
        assert kind == "Deployment" and (h.namespace, name) in deployments, h.name
        d = deployments[(h.namespace, name)]
        assert h.current_replicas == d.total_replicas
        assert (h.min_replicas or 1) <= h.current_replicas <= h.max_replicas
        assert all(c.since <= h.age for c in h.conditions if c.since is not None)
        if any(m.target and m.target.endswith("%") for m in h.metrics):
            pods = [p for p in state.get_pod_summaries(h.namespace)
                    if p.owner and p.owner.startswith(f"ReplicaSet/{name}-")]
            assert pods and all(s.resource_requests.get("cpu")
                                for p in pods
                                for s in state.get_pod_container_statuses(p.name, p.namespace).containers)


def test_endpoints_agree_with_pods_and_services(state):
    """Each address is a real pod with its IP, node and readiness; each
    Service's counts are its endpoints'; every Service has a record."""
    pods = {p.name: p for p in state.get_pod_summaries()}
    endpoints = {(e.namespace, e.service): e for e in state.get_endpoint_summaries()}
    for svc in state.get_service_summaries():
        e = endpoints[(svc.namespace, svc.name)]
        assert (svc.ready_endpoints, svc.not_ready_endpoints) == (e.ready, e.not_ready)
        for a in e.addresses:
            pod = pods[a.pod]
            assert (a.ip, a.node) == (pod.ip, pod.node), a.pod
            assert a.ready == (pod.ready_containers == pod.total_containers), a.pod


def test_usage_readings_agree_with_the_containers_they_measure(state):
    """Only running containers have readings, each sampled after its instance
    started, within its limit, with its requests and limits; and the HPA's CPU
    reading is its pods' average."""
    statuses = {(p.namespace, p.name, s.container_name): s
                for p in state.get_pod_summaries()
                for s in state.get_pod_container_statuses(p.name, p.namespace).containers}
    readings = state.get_container_metrics()
    assert readings
    for u in readings:
        s = statuses[(u.namespace, u.pod, u.container)]
        assert s.state.state_name == "Running", u.pod
        assert u.sampled < u.started, u.pod
        assert u.memory_limit_bytes is None or u.memory_bytes <= u.memory_limit_bytes
        assert u.restarts == s.restart_count
    running = {k for k, s in statuses.items() if s.state and s.state.state_name == "Running"}
    assert {(u.namespace, u.pod, u.container) for u in readings} == running
    for h in state.get_hpa_summaries():
        name = h.scale_target.split("/")[1]
        pods = [u for u in readings if u.pod.startswith(f"{name}-")]
        average = sum(u.cpu_percent_of_request for u in pods) / len(pods)
        assert abs(average - float(h.metrics[0].current.rstrip("%"))) < 1
    [node] = state.get_node_metrics()
    [n] = state.get_node_summaries()
    assert node.memory_allocatable_bytes == k8s_tools._bytes(n.allocatable["memory"])


def test_ingress_backends_agree_with_services(state):
    """A rule flagged missing points at no Service; any other names a Service
    and port that exist, with that Service's ready endpoints."""
    services = {(s.namespace, s.name): s for s in state.get_service_summaries()}
    for ing in state.get_ingress_summaries():
        for r in ing.rules + ([ing.default_backend] if ing.default_backend else []):
            svc = services.get((ing.namespace, r.service))
            if r.backend_problem:
                assert svc is None or not any(str(p.port) == r.port for p in svc.ports)
            else:
                assert svc is not None, r.service
                assert any(str(p.port) == r.port for p in svc.ports), r
                assert r.backend_ready == svc.ready_endpoints


def test_custom_resources_agree_with_their_definitions(state):
    crds = {(d.group, d.plural): d for d in state.get_custom_resource_definitions()}
    assert crds
    for (group, plural), crd in crds.items():
        for r in state.get_custom_resource_status(group, plural):
            assert r.kind == crd.kind
            assert (r.namespace is not None) == (crd.scope == "Namespaced")
            assert r.age <= crd.age
            assert all(c.since <= r.age for c in r.conditions if c.since is not None)


def test_webhook_backends_agree_with_services(state):
    """#39: a webhook's stored backend state is what the fixture's Services
    say: a problem only for a Service or port that isn't there, ready counts
    from the Service's endpoints. Its configuration is no older than the
    cluster. One that can't answer, called on pod creates, must be Ignore: with
    Fail, the pods created minutes before the capture would have been refused."""
    services = {(s.namespace, s.name): s for s in state.get_service_summaries()}
    oldest_namespace = max(n.age for n in state.get_namespaces())
    youngest_pod = min(p.age for p in state.get_pod_summaries())
    hooks = state.get_mutating_webhook_summaries() + state.get_validating_webhook_summaries()
    assert hooks
    for w in hooks:
        assert w.age <= oldest_namespace
        assert w.unserved_resources == []
        if not w.service:
            continue
        ref, _, _ = w.service.partition("/")[2].partition("/")
        name, _, port = ref.partition(":")
        svc = services.get((w.service.partition("/")[0], name))
        if w.backend_problem:
            assert svc is None or not any(str(p.port) == port for p in svc.ports), w.name
            if w.acts_on_pods("CREATE") and youngest_pod < w.age:
                assert w.failure_policy == "Ignore", w.name
        else:
            assert svc is not None and w.backend_ready == svc.ready_endpoints, w.name


def test_write_records_agree_with_the_objects(state):
    """#38: every recorded object exists with that creation time, no write
    predates its object, every Deployment's ReplicaSets carry its revisions, and
    each listed kind's objects are all there."""
    data = json.loads(BUILTIN_STATE_FILE.read_text())
    writes = data["writes"]
    ages = {("Namespace", None, n["name"]): n["age_seconds"] for n in data["namespaces"]}
    ages |= {("Node", None, n["name"]): n["age_seconds"] for n in data["nodes"]}
    for kind, key in (("MutatingWebhookConfiguration", "mutatingwebhooks"),
                      ("ValidatingWebhookConfiguration", "validatingwebhooks")):
        ages |= {(kind, None, w["configuration"]): w["age_seconds"] for w in data[key]}
    for kind, key in (("Deployment", "deployments"), ("ReplicaSet", "replicasets"),
                      ("StatefulSet", "statefulsets"), ("DaemonSet", "daemonsets"),
                      ("Service", "services"), ("ConfigMap", "configmaps"),
                      ("CronJob", "cronjobs"), ("Job", "jobs"),
                      ("PersistentVolumeClaim", "pvcs"), ("Ingress", "ingresses"),
                      ("HorizontalPodAutoscaler", "hpas")):
        ages |= {(kind, r["namespace"], r["name"]): r["age_seconds"] for r in data[key]}
    ages |= {("Pod", p["summary"]["namespace"], p["summary"]["name"]): p["summary"]["age_seconds"]
             for p in data["pods"]}
    recorded = {(o["kind"], o["namespace"], o["name"]): o for o in writes["objects"]}
    assert set(recorded) == set(ages)
    for key, o in recorded.items():
        assert o["created_offset_seconds"] == ages[key], key
        assert all(w["time_offset_seconds"] <= o["created_offset_seconds"] for w in o["writes"]), key
    revisions = {(r["namespace"], r["name"]): r["revision"] for r in data["replicasets"]}
    for (kind, ns, name), o in recorded.items():
        if kind == "ReplicaSet":
            assert o["revision"] == revisions[(ns, name)]
    pods = {(p.namespace, p.name): p.owner for p in state.get_pod_summaries()}
    for (kind, ns, name), o in recorded.items():
        if kind == "Pod":
            assert o["owner"] == pods[(ns, name)]
