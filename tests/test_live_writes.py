"""Integration tests that create the failure they check, on a real cluster.

The other live tests (test_k8s_tools_realk8s.py) only read what the cluster
happens to have, so a failure case the cluster doesn't show - an unschedulable
pod, an unbound claim - was only ever tested against fakes and the mock
fixture, whose messages were written from documentation. These create one in a
namespace of their own and delete it afterwards.

They write to the cluster, so they run only when asked:

    K8STOOLS_LIVE_WRITE=1 uv run pytest tests/test_live_writes.py -v
"""

import os
import re
import time
import uuid

import pytest
from kubernetes import client

from k8stools import composites, k8s_tools

pytestmark = pytest.mark.skipif(
    os.environ.get("K8STOOLS_LIVE_WRITE") != "1",
    reason="writes to the cluster; set K8STOOLS_LIVE_WRITE=1 to run")

PAUSE_IMAGE = "registry.k8s.io/pause:3.9"


@pytest.fixture(scope="module")
def apis():
    k8s_tools.K8S = k8s_tools.APPS_V1_API = None
    try:
        api_client = k8s_tools._binding().api_client
        core = client.CoreV1Api(api_client)
        core.list_namespace(limit=1)
    except Exception as e:
        pytest.skip(f"Could not reach a Kubernetes cluster: {e}")
    yield core, client.AppsV1Api(api_client)
    k8s_tools.K8S = k8s_tools.APPS_V1_API = None


@pytest.fixture
def namespace(apis):
    core, _ = apis
    name = f"k8stools-test-{uuid.uuid4().hex[:6]}"
    core.create_namespace(client.V1Namespace(metadata=client.V1ObjectMeta(name=name)))
    yield name
    core.delete_namespace(name)


def _until(check, timeout, what):
    """check()'s first truthy result, polling every 2s."""
    deadline = time.monotonic() + timeout
    while True:
        result = check()
        if result:
            return result
        if time.monotonic() > deadline:
            pytest.fail(f"timed out after {timeout}s waiting for {what}")
        time.sleep(2)


def test_an_unbound_claim_says_why_it_waits(apis, namespace):
    """#28, against the PV controller's own event."""
    core, _ = apis
    core.create_namespaced_persistent_volume_claim(namespace, client.V1PersistentVolumeClaim(
        metadata=client.V1ObjectMeta(name="cache"),
        spec=client.V1PersistentVolumeClaimSpec(
            access_modes=["ReadWriteOnce"], storage_class_name="k8stools-no-such-class",
            resources=client.V1VolumeResourceRequirements(requests={"storage": "1Mi"}))))

    def claim_with_events():
        [claim] = k8s_tools.get_pvc_summaries(namespace)
        return claim if claim.events else None

    claim = _until(claim_with_events, 60, "the claim's events")
    assert claim.status == "Pending"
    event = claim.events[0]
    assert (event.type, event.reason) == ("Warning", "ProvisioningFailed")
    assert 'storageclass.storage.k8s.io "k8stools-no-such-class" not found' in event.message
    assert event.object == "PersistentVolumeClaim/cache"


def test_a_pod_waiting_on_an_unbound_claim_names_it(apis, namespace):
    """The #28 follow-up: the scheduler says only that the pod has unbound claims;
    get_namespace_health adds the claim and its event, which say why."""
    core, apps = apis
    core.create_namespaced_persistent_volume_claim(namespace, client.V1PersistentVolumeClaim(
        metadata=client.V1ObjectMeta(name="cache"),
        spec=client.V1PersistentVolumeClaimSpec(
            access_modes=["ReadWriteOnce"], storage_class_name="k8stools-no-such-class",
            resources=client.V1VolumeResourceRequirements(requests={"storage": "1Mi"}))))
    labels = {"app": "db"}
    apps.create_namespaced_deployment(namespace, client.V1Deployment(
        metadata=client.V1ObjectMeta(name="db"),
        spec=client.V1DeploymentSpec(
            replicas=1, selector=client.V1LabelSelector(match_labels=labels),
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels=labels),
                spec=client.V1PodSpec(
                    termination_grace_period_seconds=0,
                    containers=[client.V1Container(
                        name="pause", image=PAUSE_IMAGE,
                        volume_mounts=[client.V1VolumeMount(name="cache", mount_path="/cache")])],
                    volumes=[client.V1Volume(
                        name="cache", persistent_volume_claim=client.V1PersistentVolumeClaimVolumeSource(
                            claim_name="cache"))])))))

    def waiting():
        h = k8s_tools.get_namespace_health(namespace)
        return next((w for w in h.workloads if w.workload == "Deployment/db"
                     and w.unscheduled and w.claims
                     and "storage class" in w.claims[0] and "ProvisioningFailed" in w.claims[0]),
                    None)

    db = _until(waiting, 90, "the pod to be reported waiting on its claim")
    [line] = db.unscheduled
    [claim] = db.claims
    print(f"\nunscheduled: {line}\nclaims: {claim}")
    assert "unbound immediate PersistentVolumeClaims" in line
    assert claim.startswith("PersistentVolumeClaim/cache: Pending, storage class "
                            "k8stools-no-such-class; ProvisioningFailed: ")
    assert 'storageclass.storage.k8s.io "k8stools-no-such-class" not found' in claim
    assert k8s_tools.get_workload_report("db", namespace).claims == db.claims


def test_a_rollout_whose_new_pod_cant_be_scheduled(apis, namespace):
    """#27, against the scheduler's and the Deployment controller's own words."""
    _, apps = apis
    labels = {"app": "web"}
    apps.create_namespaced_deployment(namespace, client.V1Deployment(
        metadata=client.V1ObjectMeta(name="web"),
        spec=client.V1DeploymentSpec(
            replicas=1, progress_deadline_seconds=15,
            selector=client.V1LabelSelector(match_labels=labels),
            template=client.V1PodTemplateSpec(
                metadata=client.V1ObjectMeta(labels=labels),
                spec=client.V1PodSpec(termination_grace_period_seconds=0, containers=[
                    client.V1Container(name="pause", image=PAUSE_IMAGE, resources=client.V1ResourceRequirements(
                        requests={"cpu": "1m", "memory": "8Mi"}))])))))
    _until(lambda: any(d.name == "web" and d.ready_replicas == 1
                       for d in k8s_tools.get_deployment_summaries(namespace)),
           120, "the first revision to be ready")

    apps.patch_namespaced_deployment("web", namespace, {"spec": {"template": {"spec": {
        "nodeSelector": {"k8stools-test/no-such-node": "true"}}}}})

    def stuck():
        h = k8s_tools.get_namespace_health(namespace)
        return next((w for w in h.workloads if w.workload == "Deployment/web"
                     and w.unscheduled and w.conditions), None)

    web = _until(stuck, 90, "the rollout to pass its progress deadline")
    assert (web.ready, web.desired) == (1, 1)  # the first revision still serves
    [line] = web.unscheduled
    assert ": not scheduled for " in line and "Unschedulable: " in line
    assert "didn't match Pod's node affinity/selector" in line
    assert web.conditions[0].startswith("Progressing=False (ProgressDeadlineExceeded): ")

    [pending] = [p for p in k8s_tools.get_pod_summaries(namespace) if p.node is None]
    assert pending.unscheduled.startswith("Unschedulable: ")
    report = k8s_tools.get_workload_report("web", namespace)
    print(f"\nunscheduled: {line}\ncondition: {web.conditions[0]}")

    def without_age(lines):  # "for 12s" can tick between the two calls
        return [re.sub(r" not scheduled for \w+: ", " not scheduled: ", l) for l in lines]

    assert without_age(report.unscheduled) == without_age(web.unscheduled)
    assert report.conditions == web.conditions

    # #29: the selector names a label no node has, so it admits none of them.
    nodes = len(k8s_tools.get_node_summaries())
    assert web.placement == [f"{pending.name}: 0 of {nodes} nodes match its nodeSelector "
                             "and required node affinity"]
    assert report.placement == web.placement


def test_a_webhook_the_namespace_selects_and_one_whose_rules_match_nothing(apis, namespace):
    """#39, against a real API server's defaults and discovery. The webhooks
    select only this test's namespace and fail open (Ignore), so nothing else
    is affected; their backend doesn't exist."""
    core, apps = apis
    admission = client.AdmissionregistrationV1Api(core.api_client)
    k8s_tools.ADMISSION_V1_API = None
    only_here = client.V1LabelSelector(match_labels={"kubernetes.io/metadata.name": namespace})

    def hook(name, rule):
        return client.V1MutatingWebhook(
            name=name, admission_review_versions=["v1"], side_effects="None",
            failure_policy="Ignore", namespace_selector=only_here, rules=[rule],
            client_config=client.AdmissionregistrationV1WebhookClientConfig(
                service=client.AdmissionregistrationV1ServiceReference(
                    namespace=namespace, name="no-such-svc")))
    config = f"{namespace}-mutating"
    admission.create_mutating_webhook_configuration(client.V1MutatingWebhookConfiguration(
        metadata=client.V1ObjectMeta(name=config), webhooks=[
            hook("pods.k8stools.test", client.V1RuleWithOperations(
                operations=["CREATE"], api_groups=[""], api_versions=["v1"], resources=["pods"])),
            hook("widgets.k8stools.test", client.V1RuleWithOperations(
                operations=["CREATE"], api_groups=["k8stools.example.com"], api_versions=["v1"],
                resources=["widgets"]))]))
    try:
        r = k8s_tools.get_webhook_configurations(namespace)
        pods, widgets = sorted((w for w in r.mutating if w.configuration == config),
                               key=lambda w: w.name)
        assert (pods.name, pods.failure_policy, pods.reinvocation_policy) == (
            "pods.k8stools.test", "Ignore", "Never")
        assert pods.rules[0].scope == "*" and pods.timeout_seconds == 10  # the API's defaults
        assert pods.backend_problem == f"Service {namespace}/no-such-svc not found"
        assert pods.unserved_resources == [] and widgets.unserved_resources == [
            "widgets.k8stools.example.com"]
        assert k8s_tools.NOTE_WEBHOOK_FAILS_OPEN in pods.notes
        assert k8s_tools.NOTE_WEBHOOK_UNSERVED in widgets.notes
        elsewhere = k8s_tools.get_webhook_configurations("default")
        assert not any(w.configuration == config for w in elsewhere.mutating)
        assert f"MutatingWebhookConfiguration/{config}: webhook pods.k8stools.test " \
               f"(namespaceSelector kubernetes.io/metadata.name={namespace})" in elsewhere.left_out

        labels = {"app": "web"}
        apps.create_namespaced_deployment(namespace, client.V1Deployment(
            metadata=client.V1ObjectMeta(name="web"),
            spec=client.V1DeploymentSpec(
                replicas=1, selector=client.V1LabelSelector(match_labels=labels),
                template=client.V1PodTemplateSpec(
                    metadata=client.V1ObjectMeta(labels=labels),
                    spec=client.V1PodSpec(termination_grace_period_seconds=0, containers=[
                        client.V1Container(name="pause", image=PAUSE_IMAGE)])))))
        _until(lambda: k8s_tools.get_pod_summaries(namespace), 60, "the pod to be created")
        report = k8s_tools.get_workload_report("web", namespace)
        print(f"\nadmission_webhooks: {report.admission_webhooks}")
        assert report.admission_webhooks == [
            f"MutatingWebhookConfiguration/{config}: webhook pods.k8stools.test; "
            f"failurePolicy Ignore; backend {namespace}/no-such-svc:443 "
            f"(Service {namespace}/no-such-svc not found); pod creates go ahead without it"]
        assert k8s_tools.NOTE_WEBHOOK_PATCH in report.notes
    finally:
        admission.delete_mutating_webhook_configuration(config)
        k8s_tools.ADMISSION_V1_API = None


BUSYBOX_IMAGE = "busybox:1.36"


def _bare_pod(name, spec):
    return client.V1Pod(metadata=client.V1ObjectMeta(name=name), spec=spec)


def _run(name, code, **spec):
    return client.V1PodSpec(restart_policy="Never", termination_grace_period_seconds=0,
                            containers=[client.V1Container(
                                name=name, image=BUSYBOX_IMAGE,
                                command=["sh", "-c", f"exit {code}"])], **spec)


def test_pods_that_finished_say_how(apis, namespace):
    """#48, against the kubelet's own phases: a pod that exited 0 Succeeded, one
    that exited 1 Failed, one past its activeDeadlineSeconds Failed with the
    kubelet's reason and message, and a Job's pod Succeeded."""
    core, _ = apis
    core.create_namespaced_pod(namespace, _bare_pod("done", _run("done", 0)))
    core.create_namespaced_pod(namespace, _bare_pod("broken", _run("broken", 1)))
    core.create_namespaced_pod(namespace, _bare_pod("deadline", client.V1PodSpec(
        restart_policy="Never", termination_grace_period_seconds=0,
        active_deadline_seconds=5,
        containers=[client.V1Container(name="pause", image=PAUSE_IMAGE)])))
    client.BatchV1Api(k8s_tools._binding().api_client).create_namespaced_job(
        namespace, client.V1Job(
            metadata=client.V1ObjectMeta(name="migrate"),
            spec=client.V1JobSpec(backoff_limit=0, template=client.V1PodTemplateSpec(
                spec=_run("migrate", 0)))))

    def finished():
        pods = {p.name: p for p in k8s_tools.get_pod_summaries(namespace)}
        jobs = k8s_tools.get_job_summaries(namespace)
        done = len(pods) == 4 and all(p.phase in ("Succeeded", "Failed") for p in pods.values())
        return pods if done and jobs and jobs[0].succeeded else None

    pods = _until(finished, 180, "every pod to finish and the Job to succeed")
    for p in pods.values():
        print(f"\n{p.name}: {p.phase} reason={p.reason} message={p.message}")
    [migrate] = [p for name, p in pods.items() if name.startswith("migrate-")]
    assert migrate.phase == pods["done"].phase == "Succeeded"
    assert (pods["broken"].phase, pods["broken"].reason) == ("Failed", None)
    deadline = pods["deadline"]
    assert (deadline.phase, deadline.reason) == ("Failed", "DeadlineExceeded")
    assert "deadline" in deadline.message

    h = k8s_tools.get_namespace_health(namespace)
    print(f"\nhealthy: {h.healthy}\nfailed_pods: {h.failed_pods}")
    assert "Pod/done Succeeded" in h.healthy
    assert "Job/migrate 1/1" in h.healthy
    assert sorted(w.workload for w in h.workloads) == ["Pod/broken", "Pod/deadline"]
    assert [line.split(", pod age")[0] for line in h.failed_pods] == [
        "Pod/broken: broken: Failed", "Pod/deadline: deadline: Failed (DeadlineExceeded)"]
    assert h.failed_pods[1].endswith(f": {deadline.message}")
    assert composites.NOTE_FAILED_PODS in h.notes
