"""PodSummary's phase, status reason and message (#48), and what the composites
make of them: a Succeeded pod isn't unhealthy, a Failed (evicted) pod is named."""

import datetime
import json
from types import SimpleNamespace

import pytest

from k8stools import k8s_tools, mock_tools
from k8stools.composites import NOTE_FAILED_PODS, namespace_health, workload_report
from k8stools.k8s_tools import (ContainerStateRunning, ContainerStateTerminated,
                                POD_MESSAGE_CHARS, PodSummary)
from k8stools.mock_state import CAPTURE_VERSION, MockState, encode_model

from test_composites import (NOW, _ago, _crashing, _deployment, _pod, _replicaset, _state,
                             _status)

UTC = datetime.timezone.utc
EVICTED = ("The node was low on resource: memory. Threshold quantity: 100Mi, "
           "available: 88Mi. Container ad was using 512Mi, request is 256Mi.")


# --- the live reader ---------------------------------------------------------------

def _live_pod(name, phase=None, reason=None, message=None, **status):
    return SimpleNamespace(
        metadata=SimpleNamespace(name=name, namespace="default",
                                 creation_timestamp=NOW - datetime.timedelta(days=1),
                                 owner_references=None),
        spec=SimpleNamespace(containers=[SimpleNamespace(name="c")], init_containers=None,
                             node_name="minikube"),
        status=SimpleNamespace(container_statuses=None, init_container_statuses=None,
                               pod_ip=None, phase=phase, reason=reason, message=message,
                               **status))


@pytest.fixture
def live(monkeypatch):
    def install(*pods):
        monkeypatch.setattr(k8s_tools, "K8S", SimpleNamespace(
            list_pod_for_all_namespaces=lambda: SimpleNamespace(items=list(pods))))
        return {p.name: p for p in k8s_tools.get_pod_summaries()}
    return install


def test_phase_reason_and_message_come_from_the_pod_status(live):
    pods = live(_live_pod("web", "Running"),
                _live_pod("job-x", "Succeeded"),
                _live_pod("ad-x", "Failed", "Evicted", EVICTED))
    assert (pods["web"].phase, pods["web"].reason, pods["web"].message) == ("Running", None, None)
    assert pods["job-x"].phase == "Succeeded"
    assert (pods["ad-x"].phase, pods["ad-x"].reason, pods["ad-x"].message) == \
        ("Failed", "Evicted", EVICTED)


def test_a_long_message_is_cut_and_says_so(live):
    [pod] = live(_live_pod("ad-x", "Failed", "Evicted", "x" * 1000)).values()
    assert pod.message == "x" * POD_MESSAGE_CHARS + " ..."


def test_a_message_that_fits_is_not_marked(live):
    [pod] = live(_live_pod("ad-x", "Failed", "Evicted", "x" * POD_MESSAGE_CHARS)).values()
    assert pod.message == "x" * POD_MESSAGE_CHARS


def test_phase_unknown_is_given_as_the_api_gives_it(live):
    """A node that stopped reporting: the kubelet can't say what its pods are doing."""
    [pod] = live(_live_pod("web", "Unknown", "NodeLost",
                           "Node minikube which was running pod web is unresponsive")).values()
    assert (pod.phase, pod.reason) == ("Unknown", "NodeLost")
    assert pod.message.startswith("Node minikube")


def test_a_status_without_them_gives_none(live):
    pod = _live_pod("new")
    for field in ("phase", "reason", "message"):
        delattr(pod.status, field)
    assert live(pod)["new"].phase is None


def test_the_description_names_the_phase():
    assert "phase" in k8s_tools.get_pod_summaries.__doc__


# --- capture and replay --------------------------------------------------------------

def _capture(*summaries):
    return MockState(json.loads(json.dumps({
        "version": CAPTURE_VERSION, "captured_at": NOW.isoformat(), "redacted": False,
        "pods": [{"summary": s} for s in summaries]})), frozen=True)


def test_phase_reason_and_message_survive_a_capture():
    pod = PodSummary(name="ad-x", namespace="default", total_containers=1,
                     ready_containers=0, restarts=0, last_restart=None,
                     age=datetime.timedelta(hours=2), phase="Failed", reason="Evicted",
                     message=EVICTED)
    [back] = _capture(encode_model(pod, NOW)).get_pod_summaries()
    assert (back.phase, back.reason, back.message) == ("Failed", "Evicted", EVICTED)


def test_a_capture_before_the_phase_replays_it_as_none():
    """Absent is unknown: an older capture doesn't say every pod is Running."""
    [back] = _capture({"name": "p", "namespace": "default", "total_containers": 1,
                       "ready_containers": 1, "restarts": 0, "last_restart_seconds": None,
                       "age_seconds": 60.0}).get_pod_summaries()
    assert (back.phase, back.reason, back.message) == (None, None, None)


def test_the_mock_fixture_has_a_phase_for_every_pod():
    phases = {p.name: p.phase for p in mock_tools.get_pod_summaries()}
    assert None not in phases.values()
    assert phases["cleanup-28999999-t4xk9"] == "Succeeded"
    assert phases["checkout-5f6d8c9b7-h4n7t"] == "Pending"


# --- the composites --------------------------------------------------------------------

def _with_phase(record, phase, reason=None, message=None):
    record["summary"].update(phase=phase, reason=reason, message=message)
    return record


def _done(pod):
    started = _ago(hours=2)
    return _status(pod, pod, ContainerStateTerminated(
        exit_code=0, reason="Completed", started_at=started,
        finished_at=started + datetime.timedelta(seconds=30)))


def _evicted(pod):
    started = _ago(days=1)
    return _status(pod, "ad", ContainerStateTerminated(
        exit_code=137, reason="ContainerStatusUnknown", started_at=started,
        finished_at=_ago(hours=3)))


def _running(pod):
    return _status(pod, "ad", ContainerStateRunning(started_at=_ago(hours=3)), ready=True)


@pytest.fixture
def evicted():
    """A Deployment whose evicted pod was replaced, and two bare pods."""
    return _state(
        deployments=[_deployment("ad", 1, 1)],
        replicasets=[_replicaset("ad-1", "ad")],
        pods=[_with_phase(_pod("ad-1-old", "ReplicaSet/ad-1", _evicted("ad-1-old")),
                          "Failed", "Evicted", EVICTED),
              _with_phase(_pod("ad-1-new", "ReplicaSet/ad-1", _running("ad-1-new"), ready=1),
                          "Running"),
              _with_phase(_pod("migrate", None, _done("migrate")), "Succeeded"),
              _with_phase(_pod("debug", None, _evicted("debug")), "Failed", "Evicted",
                          EVICTED)])


def test_a_succeeded_pod_is_not_unhealthy(evicted):
    h = namespace_health(evicted, "default")
    assert "Pod/migrate Succeeded" in h.healthy
    assert "Pod/migrate" not in [w.workload for w in h.workloads]


def test_a_failed_pod_is_named_with_its_reason_and_message(evicted):
    h = namespace_health(evicted, "default")
    # The replacement serves, so the Deployment is healthy, and says so with the eviction.
    assert "Deployment/ad 1/1, 1 pod Failed (Evicted)" in h.healthy
    [debug] = [w for w in h.workloads if w.workload == "Pod/debug"]
    assert debug.failed_pods == [f"debug: Failed (Evicted), pod age 1d0h: {EVICTED}"]
    assert NOTE_FAILED_PODS in h.notes


def test_the_result_lists_every_failed_pod_by_workload(evicted):
    """One place to look, healthy workloads' pods included: no parsing their lines."""
    assert namespace_health(evicted, "default").failed_pods == [
        f"Deployment/ad: ad-1-old: Failed (Evicted), pod age 1d0h: {EVICTED}",
        f"Pod/debug: debug: Failed (Evicted), pod age 1d0h: {EVICTED}"]


def test_a_recovering_workload_names_its_failed_pods():
    state = _state(
        deployments=[_deployment("ad", 1, 1)],
        replicasets=[_replicaset("ad-1", "ad")],
        pods=[_with_phase(_pod("ad-1-old", "ReplicaSet/ad-1", _evicted("ad-1-old")),
                          "Failed", "Evicted", EVICTED),
              _with_phase(_pod("ad-1-new", "ReplicaSet/ad-1",
                               _crashing("ad-1-new", "ad", gap=10, restarts=1), 1, ready=1),
                          "Running")])
    h = namespace_health(state, "default")
    [ad] = h.recovering
    assert ad.failed_pods == [f"ad-1-old: Failed (Evicted), pod age 1d0h: {EVICTED}"]
    assert h.failed_pods == [f"Deployment/ad: {ad.failed_pods[0]}"]
    assert NOTE_FAILED_PODS in h.notes


def test_an_unknown_pod_is_not_a_failed_one():
    state = _state(pods=[_with_phase(_pod("web", None, _evicted("web")), "Unknown", "NodeLost")])
    h = namespace_health(state, "default")
    assert [w.workload for w in h.workloads] == ["Pod/web"]
    assert not h.failed_pods and not h.workloads[0].failed_pods


def test_no_failed_pods_no_note():
    h = namespace_health(_state(pods=[_with_phase(_pod("migrate", None, _done("migrate")),
                                                  "Succeeded")]), "default")
    assert h.healthy == ["Pod/migrate Succeeded"]
    assert h.failed_pods == [] and NOTE_FAILED_PODS not in h.notes


def test_the_workload_report_lists_failed_pods(evicted):
    r = workload_report(evicted, "ad", "default")
    assert r.failed_pods == [f"ad-1-old: Failed (Evicted), pod age 1d0h: {EVICTED}"]
    assert NOTE_FAILED_PODS in r.notes


def test_a_capture_without_phases_reads_as_before():
    """No phase recorded: a bare pod that isn't ready is still reported, as before."""
    h = namespace_health(_state(pods=[_pod("migrate", None, _done("migrate"))]), "default")
    assert [w.workload for w in h.workloads] == ["Pod/migrate"]
    assert not h.workloads[0].failed_pods
