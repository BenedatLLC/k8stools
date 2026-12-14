# Tool reference

The full description of every tool's parameters and output, field by field.

The tools' own descriptions, which an MCP client sends to the model on every
turn, are kept short (a test holds each to 700 characters). The detail lives here,
and in two places in the results themselves:

## Notes in results

Warnings that apply to a particular result come back with it, so an agent sees
them when they matter instead of carrying them on every turn. Nineteen models have a
`notes` list, empty unless a warning applies. Notes are derived from the item's
own fields, so live calls and replayed captures (including captures made before
notes existed) give the same notes; captures don't store them.

| Model | When | Note |
|---|---|---|
| `NodeSummary` | it has a `Ready` time | Ready's time changes only when its status does: a restart that never went NotReady doesn't reset it, so it isn't uptime. For the node's last start, see its Starting/Rebooted events or kube-proxy's started_at. |
| `EventSummary` | `count` > 1 | count covers first_seen to last_seen. Updates are rate-limited (after 25, at most one per 5 minutes per object and type), so both can lag; first_seen is where this record starts, not necessarily when the problem did. |
| `EventSummary` | `reason` is `BackOff` | BackOff repeats while a container waits, so this count is several times the number of restarts; count restarts from restart_count or Created events. |
| `PodSummary` | it has restarts and isn't fully ready | last_restart is when a container last terminated (in CrashLoopBackOff, its last crash), not when it was restarted. |
| `ContainerStatus` | waiting after a restart | Waiting with no running instance: its logs, with previous=False or True, are the last terminated instance's. |
| `ContainerStatus` | `last_state` has `ran_for` | last_state.ran_for is how long that instance ran; restarts are further apart, by the back-off between its finished_at and the next start. |
| `PodContainerStatuses` | `init_containers` is None | Init container statuses weren't recorded (the capture predates them, or they couldn't be read). That doesn't mean there are none: the pod spec lists any. |
| `PodContainerStatuses` | an init container hasn't exited 0 | An init container hasn't completed. App containers don't start until every init container has exited 0. |
| `DaemonSetSummary` | no `node_selector` | No nodeSelector, but affinity or tolerations may still limit its nodes; desired_number_scheduled is the actual count. |
| `HpaSummary` | at `max_replicas` | At maxReplicas: it can't add replicas, whatever its metrics say. See the ScalingLimited condition. |
| `EndpointSummary` | no ready endpoints | No ready endpoints: traffic sent to this Service has no pod to reach. |
| `IngressSummary` | a backend doesn't resolve | A backend doesn't resolve: see the rule's backend_problem. Requests matching that rule can't reach a pod. |
| `IngressSummary` | a backend Service has no ready endpoints | A backend Service has no ready endpoints (backend_ready 0): requests matching that rule can't reach a pod. |
| `NetworkPolicySummary` | its selector matches no pod | Its pod selector matches no pod in the namespace now. It applies to any pod created later with matching labels. |
| `NetworkPolicySummary` | it restricts egress and no rule allows port 53 (a named port could be 53, so one of those doesn't count) | No egress rule here allows port 53 (DNS). Unless another policy selecting the same pods allows it, they can't look up names. |
| `CustomResourceStatus` | `observed_generation` < `generation` | observed_generation < generation: its controller hasn't yet acted on the latest spec change, so the conditions may describe the previous spec. |
| `CustomResourceStatus` | no conditions | No status.conditions: this resource reports its state some other way, which this tool doesn't read. |
| `ContainerUsage` | no reading | No reading: the container isn't running, or started within about one metrics-server scrape interval. |
| `ContainerUsage` | the last instance was OOM-killed, or ended abnormally and the current one started within 10 minutes | "The last instance ended OOMKilled 6m ago; this sample is from the current one, started 58s ago." followed by: A sample averages a short window: a spike that ends in an OOM kill usually never appears in one. |
| `ResourceQuotaSummary` | a resource's `used` >= `hard` | A resource here is at its hard limit (used >= hard): the API refuses any new object that would add to it, so a controller creating pods reports FailedCreate and the pods never exist. |
| `QuotaSummaries` | replay: the capture doesn't record ResourceQuotas, or LimitRanges | This capture doesn't record ResourceQuotas (LimitRanges), so they are unknown, not absent. |
| `QuotaSummaries` | live: the role may not list ResourceQuotas, or LimitRanges | Not readable with these credentials (403 Forbidden), so unknown rather than absent: ResourceQuotas (LimitRanges). |
| `DeploymentSummary` | an update may take every replica out of service | This Deployment's rollout strategy lets an update take every replica out of service at once (Recreate, or maxUnavailable resolving to at least the replica count): if the new revision's pods don't become ready, none are serving. |
| `DeploymentSummary` | replay of a capture made before 4.7.0 | This capture doesn't record the rollout strategy (made before 4.7.0), so it is unknown, not the default. |
| `ServiceSummary` | `internal_traffic_policy` is `Local` and the Service isn't headless | internalTrafficPolicy Local: kube-proxy sends traffic from inside the cluster only to the Service's endpoints on the caller's own node. A caller on a node with no ready endpoint has its connections dropped: no error and no response, until its own timeout. |
| `ServiceSummary` | `external_traffic_policy` is `Local` | externalTrafficPolicy Local: traffic reaching a node from outside the cluster (NodePort, load balancer) goes only to endpoints on that node, keeping the client's source IP. A node with no ready endpoint drops it; for a LoadBalancer Service, that node also fails the load balancer's health check. |
| `ServiceSummary` | replay of a capture made before 4.7.0 | This capture doesn't record the Service's routing fields (traffic policies, session affinity, traffic distribution, publishNotReadyAddresses; made before 4.7.0), so they are unknown, not the defaults. |
| `WebhookSummary` | its backend can't answer (`backend_problem`) and `failure_policy` is `Fail` | Its backend can't answer (see backend_problem) and failurePolicy is Fail: the API server refuses every request its rules match, e.g. a controller's pod creates (FailedCreate events), until the backend is back. |
| `WebhookSummary` | its backend can't answer and `failure_policy` is `Ignore` | Its backend can't answer (see backend_problem) and failurePolicy is Ignore: requests its rules match go ahead without it. |
| `WebhookSummary` | `unserved_resources` isn't empty | Some of its rules name resources this API server doesn't serve (unserved_resources): those rules match nothing until the resource is served (for a custom resource, until its CRD is installed). |
| `WebhookSummary` | it has `match_conditions` | It is called only for requests its matchConditions (CEL expressions) accept; k8stools doesn't evaluate them. |
| `WebhookSummary` | with a namespace: its objectSelector matches none of the namespace's pods | Its objectSelector matches none of the namespace's current pods: it acts on a new pod only if that pod's labels match. |
| `WebhookConfigurations` | it lists a mutating webhook | The API doesn't record what a mutating webhook changed. A pod it changed at creation differs from its workload's template: compare the pod's spec (get_pod_spec) with what the workload asks for. |
| `WebhookConfigurations` | with a namespace whose labels aren't known | The namespace's labels aren't known (not readable with these credentials, or not recorded in this capture), so webhooks weren't filtered by namespaceSelector. |
| `WebhookConfigurations` | live: the role may not list Mutating (Validating) WebhookConfigurations; replay: the capture doesn't record them | Not readable with these credentials (403 Forbidden), so unknown rather than absent: MutatingWebhookConfigurations. / This capture doesn't record MutatingWebhookConfigurations, so they are unknown, not absent. (Likewise for ValidatingWebhookConfigurations.) |
| `RecentChanges` | from write records (always, live) | Each object keeps only the time of each client's latest write (per operation and subresource), not what it changed or earlier writes; a deletion leaves no trace. An object whose recorded writes are all controllers' counts as theirs. Secrets are listed by name only, and only if the role may list them. Events and Leases are left out: they are written continually. |
| `RecentChanges` | a change has a `revision` | revision: the workload revision created within 5s after that write. That is when the two happened, not a recorded cause. |
| `RecentChanges` | replay of a capture without write records | This capture has no write records (made before 4.7.0): only objects created within the window are listed, from their ages, without who created them, and only of the kinds it records. Updates aren't recorded. Objects a controller owns (pods, ReplicaSets) are left out. |
| `ContainerUsage` | memory at 90% or more of its limit | Memory is the working set: memory in use plus recently used file cache, which the kernel reclaims before an OOM kill. Near the limit is common; it isn't proof a kill is coming. |

`get_workload_history` returns its caveats in the result's `limits` list.

**Logs** are plain text, so the log tools (`get_logs_for_pod_and_container`,
`get_logs_for_job`, `get_logs_for_cronjob`) put a note on a line of its own at
the top, starting `[k8stools] note: `, which is not the container's output. A
log gets a note when the container is waiting (e.g. in CrashLoopBackOff) after a
restart: there is no running instance, so `previous=False` and `previous=True`
both return the last terminated instance's log.

When the instance's log file is gone, the log tools raise `K8sLogReclaimed` (a
`K8sApiError`) rather than return the kubelet's `unable to retrieve container logs
for ...` message, which agents read as the container's output even with a note
above it. The error says which instance it was, and that this is not a tool
failure.

A log also gets a note when `tail` left earlier lines out, saying where the lines
shown start and where the log does (#34), e.g. `These 1000 lines start at
2025-12-15T17:55:44Z; the log starts at 2025-12-15T17:42:19Z.
get_log_pattern_summary searches all of it.` Replaying a capture that cut the log
at its line limit, the note says where the capture's record starts and, when the
capture recorded it, where the log began. No note is added for lines left out by
`since_seconds`: that is what was asked for.

Captures store logs without these lines, and replay adds them for the replayed
state. Strip lines starting with `[k8stools] note: ` (the constant
`k8s_tools.LOG_NOTE_PREFIX`) to get the container's output alone.

## Errors

A tool that can't answer raises an exception. In Python that is a `K8sApiError`
(including `K8sLogReclaimed`, `K8sMetricsUnavailable`, `K8sNotRecorded` on
replay, and `K8sForbidden` for a 403) or a `K8sConfigError`.
A failure to reach the API server propagates as the HTTP client's error, except
from the log readers, which raise `K8sApiError`.

Over MCP, these come back as an error result (`is_error: true`) whose text is the
reason, after the library's `Error executing tool <name>: ` prefix, e.g.:

- `Error fetching pod 'x' in namespace 'default': 404 Not Found: pods "x" not found`
- `Error fetching pods: 403 Forbidden: pods is forbidden: User "agent" cannot list resource "pods" ...`
- `can't reach the Kubernetes API server at https://10.0.0.1:6443: Failed to establish a new connection: [Errno 111] Connection refused`
- the reclaimed-log explanation (see above).

The text is redacted like a result. An unexpected exception (a bug) shows only
`Error executing tool <name>`, with the traceback in the server's log.

## Tools

The sections below began as the tools' long descriptions (2.4.0) and are
maintained by hand. Tools are listed in the order of `k8s_tools.TOOLS`.

### `get_cluster_info`

```python
get_cluster_info() -> ClusterInfo
```

Report which Kubernetes cluster these tools are bound to. Call this first
when more than one cluster could be involved, and before drawing conclusions
that depend on which cluster the data came from.

The binding is made once (at server startup, or on the first tool call) and
shared by every tool, so all tools answer from this cluster.

#### Returns

ClusterInfo
An object with the following fields:

- **`source`** (`str`): "kubeconfig" (bound through a kubeconfig context), "in-cluster" (the service account of the pod the server runs in), "capture" (a recorded snapshot of a cluster being replayed, not a live cluster), or "supplied" (a Python caller bound a client of its own with `use_api_client`; never from the MCP server).
- **`context`** (`Optional[str]`): The kubeconfig context name. None for in-cluster config, and for a capture that did not record one.
- **`server`** (`Optional[str]`): URL of the cluster's API server.
- **`kubeconfig`** (`Optional[str]`): Path of the kubeconfig file (or ``:``-separated list of files) the binding was read from. None unless source is "kubeconfig".
- **`server_version`** (`Optional[str]`): Kubernetes version reported by the API server, e.g. "v1.31.2". None if the server could not be reached, or the capture did not record it.
- **`captured_at`** (`Optional[datetime.datetime]`): For a capture, when it was taken; every age and timestamp the tools return is relative to that moment. None for a live cluster.

### `get_namespace_health`

```python
get_namespace_health(namespace: str = 'default') -> NamespaceHealth
```

What is wrong in a namespace, and where, in one call: a full entry for each
unhealthy workload (Deployment, StatefulSet, DaemonSet, Job, or a pod nothing
owns), and one line for each healthy one. Built from the other tools, so it
answers the same way from a replayed capture. It states facts and fixed
Kubernetes semantics, never a diagnosis.

Pods are linked to workloads by their controlling owner (`PodSummary.owner`).
Captures taken before 2.3.0 recorded no owners, so a pod without one is matched
by its generated name instead (`<replicaset>-<5 chars>`, `<statefulset>-<n>`,
`<job>-<5 chars>`, `<daemonset>-<5 chars>`), and a note says so. A workload none
of whose pods can be found reports `restarts` as unknown (absent), not 0.

From a capture that doesn't record a kind (it predates it, or didn't collect it),
the kinds read here that weren't recorded are named in one note, "Not recorded in
this capture, so unknown rather than absent: DaemonSets, Service endpoints.", and
contribute nothing else: a DaemonSet's pods aren't assessed, and Services have no
endpoint lines. The tool for such a kind raises `K8sNotRecorded` on replay. A
kind the capture couldn't read is named the same way, as "NetworkPolicies (not
readable when captured)". Live, a kind the account may not read (a 403) is
named in "Not readable with these credentials (403 Forbidden), so unknown rather
than absent: HorizontalPodAutoscalers.", and likewise contributes nothing else;
the report doesn't fail. Pods, container statuses and pod specs are still
required.

Restart cadence comes from container status, not event counts: event records lag
what they count (see `get_events`), so an event-derived rate is an average over
the record, not the current rhythm.

Restart history isn't estimated. Kubernetes keeps only each container's restart
count and last termination, so when any workload has restarts, both composite
tools add a fixed note (`NOTE_RESTART_HISTORY`) saying that earlier terminations
and when restarts began aren't available from the API, that a restart count
over the pod's age is not a rate, and pointing to metrics
(e.g. `kube_pod_container_status_restarts_total`) or centralized logs.

#### Returns

- **`namespace`** (`str`)
- **`workloads`** (`list[WorkloadHealth]`): the unhealthy workloads, by name. A workload is healthy when all desired pods are ready, no container is waiting, every init container has completed, every pod has a node, (for a Deployment) no condition is failing, and (for a Job) no exit failed. A completed init container's exit 0 is not a termination; one that hasn't completed is, and the entry's `notes` name it (e.g. "Init container 'migrate': Waiting (CrashLoopBackOff)"). Native sidecars count as app containers. Each has:
  - **`workload`** (`str`): "Kind/name", e.g. "Deployment/ad", or "Pod/name" for a pod nothing owns. Such a pod in phase `Succeeded` ran to completion and is healthy: "Pod/name Succeeded".
  - **`ready`**, **`desired`** (`int`): ready and desired pods; for a Job, 1/1 once it succeeded. Mid-rollout this counts the pods serving, which may be the old revision's.
  - **`unscheduled`** (`list[str]`): its pods that have no node, with how long and the scheduler's reason: "ad-7d9f-x2k: not scheduled for 3h12m: Unschedulable: 0/3 nodes are available: 3 node(s) didn't match Pod's node affinity/selector." Such a pod has no containers, so it is in no other field. From a capture made before 4.1.0 the reason reads "reason not recorded"; a pod there counts as unscheduled when it has neither a node nor any container status.
  - **`claims`** (`list[str]`): the claims those pods mount that aren't Bound, each with its status, storage class and newest event: 'PersistentVolumeClaim/cache: Pending, storage class fast-ssd; ProvisioningFailed: storageclass.storage.k8s.io "fast-ssd" not found'. The scheduler says only "pod has unbound immediate PersistentVolumeClaims"; why a claim is unbound is in the claim's events. A claim with none reads "no events recorded" (events expire, by default after an hour). Read from `get_pvc_summaries`, only when some pod is unscheduled; empty when claims can't be read, and from a capture that doesn't record claims (named in the note on what wasn't recorded).
  - **`placement`** (`list[str]`): for each of those pods, how many nodes its `nodeSelector` and required node affinity admit, out of all nodes, and how many of the admitted nodes have a NoSchedule or NoExecute taint it doesn't tolerate: "ad-7d9f-x2k: 0 of 5 nodes match its nodeSelector and required node affinity", or "...: 2 of 5 nodes match ...; of those, 2 have a NoSchedule or NoExecute taint it doesn't tolerate". A pod with neither constraint reads "no nodeSelector or required node affinity, so all nodes match (5)". The scheduler's message can't answer this: its filters stop at the first that rejects a node, so a node it reports as tainted may not match the selector either. This is k8stools' own evaluation (the result's notes say so), with the API's rules: `nodeSelector` is label equality; `nodeSelectorTerms` are ORed, a term's `matchExpressions` and `matchFields` (`metadata.name`) ANDed, an empty term matches nothing; `Gt`/`Lt` compare integers and don't match a label that isn't one. Resources, ports, volumes, topology spread and pod (anti-)affinity aren't counted; a cordoned node counts through its `node.kubernetes.io/unschedulable` taint. Nodes are read once per call, only when some pod is unscheduled; when they or the pod's spec can't be read, the line says "not evaluated" and why.
  - **`conditions`** (`list[str]`): a Deployment's failing conditions in its controller's words: `Progressing=False` (e.g. `ProgressDeadlineExceeded`: the rollout made no progress within `progressDeadlineSeconds`, 10 minutes by default) or `ReplicaFailure=True` (e.g. `FailedCreate`: a ResourceQuota or an admission webhook rejected its pods, so there may be no pod to show).
  - **`restarts`** (`int`): container restarts across the workload's pods; absent when none of its pods could be found.
  - **`last_termination`** (`Termination`): the most recent termination across its pods and containers:
    - **`pod`**, **`container`**
    - **`exit_code`** and **`exit_meaning`**: the code's fixed meaning, e.g. 137 is "killed by SIGKILL (128+9)".
    - **`reason`**: Kubernetes' recorded reason (OOMKilled, Error, Completed, ...), shown beside the exit code; a note says when the two disagree (137 without OOMKilled).
    - **`instance_lifetime`**: how long that instance ran.
    - **`finished`**: time since it finished.
    - **`restart_gap`**: the back-off from finishing to the next start, or, while the container is still waiting, the wait so far. Restarts are lifetime + gap apart.
    - **`waiting`**: the current waiting reason, e.g. CrashLoopBackOff.
  - **`autoscaler`** (`str`): its HPA in a line, e.g. "HPA cart: 3 replicas (min 1, max 3), at max; cpu 92%/80%".
  - **`services`** (`list[str]`): Services sending traffic to its pods, e.g. "Service/ad: 0 ready, 1 not ready". Linked through their endpoints, which name the pods they selected, ready or not.
  - **`usage`** (`list[str]`): each container's current usage, e.g. "ad: memory 140Mi of 300Mi (46.7%), cpu 850m", or "ad: no reading". The readings' notes (e.g. that the sample is from a fresh instance after an OOM kill) are added to the workload's `notes`.
  - **`failed_pods`** (`list[str]`): its pods in phase `Failed`, with `status.reason` and `message` as `get_pod_summaries` gives them: "ad-7d9f-x2k: Failed (Evicted), pod age 3h12m: The node was low on resource: memory. ...". A Failed pod doesn't make its workload unhealthy by itself (an evicted pod stays after its replacement is serving), and Kubernetes keeps one until it is deleted or garbage-collected without recording when it failed; the pod's age is since its creation (`NOTE_FAILED_PODS`).
  - **`memory`** (`str`): the memory limit against the request, e.g. "limit 300Mi = request", "limit 512Mi, request 256Mi", "no limit"; per container when they differ. From the containers' applied resources, as `get_pod_container_statuses` reports them (the pod spec's when the status has none, on clusters before 1.33).
  - **`template_changed`** (`timedelta`): time since the pod template last changed (the current revision's age, from `get_workload_history`). Not how long the workload has been healthy.
  - **`notes`** (`list[str]`)
- **`services_without_ready_endpoints`** (`list[str]`): Services with nowhere to send traffic, e.g. "Service/ad: 0 ready, 1 not ready".
- **`ingress_problems`** (`list[str]`): Ingress rules that can't reach a pod: a backend that doesn't resolve, or one with no ready endpoints, e.g. "Ingress/shop: shop.example.com/old -> legacy:80: Service 'legacy' not found".
- **`network_policies`** (`list[str]`): one line per NetworkPolicy in the namespace, at most 10, with when it was created (its age), the pods it selects and what it allows, e.g. "NetworkPolicy/frontend-block-all-ports (created 5m55s ago) selects 1 pod (frontend-675fd7b5c5-8qrfh): allows all ingress". The age is since the policy was created, so an edit since then doesn't show; on replay it advances like every other age. Listed whether or not the workloads they select are healthy: a policy can be what a healthy workload's callers fail against. `get_workload_report` combines them per workload. When the policies can't be read, a note says why; a capture that didn't record them names them in the not-recorded note.
- **`resource_quotas`** (`list[str]`): one line per ResourceQuota in the namespace, at most 10, with when it was created and every resource it limits, used/hard and the percent, e.g. "ResourceQuota/otel-demo-memory (created 4m45s ago): memory 1901Mi/1433.6Mi (132%; hard written as 1503238553600m)" (ITBench Scenario 102, whose quota is the fault). A hard limit not in a binary unit (milli-units, plain bytes) is shown in `used`'s binary unit, with the quota's own form after the percent; one already in a binary unit (2Gi against 1536Mi) is as written. Scopes follow the name when set. No threshold picks which resources to show; a namespace has few quotas. A quota at its limit adds its note to `notes`: the API then refuses new pods, so a workload can be short of pods with none failing. Unrecorded or unreadable quotas are named in a note, never read as none.
- **`recovering`** (`list[WorkloadHealth]`): workloads that pass the healthy rule (all ready, nothing waiting) but have a container that restarted within the last 24 hours: its last termination finished then, and it is running again. Same fields as `workloads`, with `last_termination` the most recent restart. Most recent first, at most 10. A Job's finished container and a completed init container are not restarts. "Ready" is not "healthy": a workload that restarts and recovers would otherwise be listed as healthy, and answers quote that word.
- **`recovering_more`** (`list[str]`): recovering workloads past the first 10, one line each, e.g. "Deployment/w10 1/1, 5 restarts, last terminated 11h0m ago: exit 137 (OOMKilled)".
- **`healthy`** (`list[str]`): one line per healthy workload (as defined under `workloads`, and no restart within 24 hours), e.g. "Deployment/cart 3/3", with what's worth knowing about it added: restarts, its Failed pods with their reasons ("1 pod Failed (Evicted)"), "HPA at max 3", or "memory at 99.8% of limit" when a container is at 90% or more of its memory limit (with the working-set note in `notes`).
- **`common_failures`** (`list[FailureGroup]`): two or more unhealthy workloads whose last terminations share an exit code, reason and memory shape. The signature also gives their instance lifetimes ("lifetimes 2s-20s"), which are shown rather than required to match: one workload's instances can live 7s, 20s and 2m on successive restarts. A shared signature is a fact worth checking for a common cause, not a conclusion.
- **`failed_pods`** (`list[str]`): every pod in phase `Failed` in the namespace, healthy workloads' included, sorted, each after its workload: "Deployment/ad: ad-1-old: Failed (Evicted), pod age 1d0h: The node was low on resource: memory. ...". The one place a program finds them: a healthy workload's line only counts its Failed pods, and the workload entries' `failed_pods` cover only unhealthy and recovering workloads. When it isn't empty, `notes` has `NOTE_FAILED_PODS`.
- **`notes`** (`list[str]`)

Empty fields are left out of the result.

### `get_workload_report`

```python
get_workload_report(name: str, namespace: str = 'default', kind: Optional[str] = None, log_lines: int = 20, grep: Optional[str] = None) -> WorkloadReport
```

Everything about one workload in one call: what an agent otherwise gathers from
container statuses, events, logs, the pod spec and workload history. Built from
those tools, so it answers the same way from a replayed capture.

#### Parameters

- **`name`**, **`namespace`**: the workload.
- **`kind`**: Deployment, StatefulSet, DaemonSet or Job. Found by name if omitted; an error if the name is ambiguous.
- **`log_lines`**: lines per log tail, at most 100. Lines longer than 300 characters are cut; a matching line with `grep` keeps its timestamp and a window around the match.
- **`grep`**: search each whole log, of every pod up to 10 (a note names the rest), for this regular expression (case-insensitive; a plain substring if it isn't a valid regex), as `get_log_pattern_summary` does, rather than the tail. Each `LogTail` then holds every match, or when there are more than `log_lines`, the first, the last, and evenly spaced between (a note says so), with `matches`, `searched_lines` and `searched_from`. Before 4.6.0 the search covered only the last 1000 lines, and a grep that found nothing there read as nothing in the log.

#### Returns

- **`workload`**, **`ready`**, **`desired`**
- **`unscheduled`**, **`claims`**, **`placement`**, **`conditions`**, **`failed_pods`** (`list[str]`): as in `get_namespace_health`.
- **`containers`** (`list[ContainerEssentials]`): per container of the focus pod: `image`, `requests`, `limits`, and `probes` (e.g. "liveness: httpGet :8080/healthz every 10s, fails after 3", or "none configured"). Native sidecars come after the app containers, with `sidecar: true`.
- **`init_containers`** (`list[ContainerEssentials]`): the focus pod's init containers, from its spec. Always present: `[]` means it has none.
- **`instances`** (`list[Instance]`): every pod's containers now: `pod_age` (time since the pod was created; when its restarts happened isn't recorded), `state`, `started` (time since the current instance started), `ready`, `restarts`, and `last_termination` as in `get_namespace_health`.
- **`init_instances`** (`list[Instance]`): init container instances, in every pod, that haven't completed (exited 0), with a note; omitted when all have. When a capture didn't record init statuses, a note says so rather than this reading as "all completed". The logs of the focus pod's pending init containers are included in `logs`.
- **`events`** (`list[EventLine]`): events for the workload, its ReplicaSets and its pods, merged where they differ only in which object they name (`objects` counts them, and `count` sums them), newest first, at most 20. Events for other kinds that share the name (a Service called like the Deployment) are left out.
- **`logs`** (`list[LogTail]`): current and previous log tails of the focus pod, the one most in trouble: a waiting container first, then most restarts (on a tie, the first listed). Then the other pods', by name: with `grep`, every log of up to 10 pods, each with its `matches` (0 included); without, a 5-line tail of each current container for up to 5 other pods. Lines past the focus pod's share a 100-line limit across the report; a pod whose log wasn't read is named in `notes`. `lines_from` is the timestamp of the first line shown and `log_starts` where the log begins, when known: equal, the whole log is shown; `log_starts` omitted, where it begins is unknown (a capture before 4.6.0), never that the lines are all of it. A note line the log tool added (e.g. that a waiting container's log is its last instance's) is moved into the tail's `notes`. Without `grep`, a tail cut from a longer log has the log tool's note saying where the log starts. With `grep`, `matches` (how many lines matched), `searched_lines` and `searched_from` (the first searched line's timestamp) say how much was searched. When that instance's log file is gone, the tail has `available: false`, `reason` (`LOG_RECLAIMED_REASON`) and no `lines`; so does a log a replayed capture didn't record, with a reason saying so. `available` is omitted when the log was read.
- **`last_change`** (`LastChange`): the current revision from `get_workload_history`: `revision`, `age`, `reused`, `rollout_restart`, and `changes` as "field: before -> after".
- **`rollout_strategy`** (`Optional[str]`): a Deployment's rollout strategy and what it lets an update do, with the percents resolved as the Deployment controller resolves them (maxUnavailable rounded down, maxSurge up, and one unavailable when both come to 0, capped at the replica count): "RollingUpdate: maxUnavailable 100%, maxSurge 0; of 1 replica, at most 1 unavailable and 0 extra during an update", or "Recreate: every pod is stopped before any of the new revision's pods start". `minReadySeconds` follows when not 0, `progressDeadlineSeconds` when not 600. When an update may take every replica out of service, `notes` says so: a new revision whose pods never become ready then leaves none serving. None for other kinds, and for a capture made before 4.7.0 (with a note).
- **`config`** (`list[ConfigReference]`): the ConfigMaps and Secrets it uses, as in `get_workload_history`.
- **`autoscaler`** (`HpaSummary`): its HPA, if one scales it.
- **`services`** (`list[EndpointSummary]`): Services sending traffic to its pods, with each backend's state.
- **`service_routing`** (`list[str]`): those Services' routing fields that aren't the defaults, one line per Service, e.g. "Service/checkout: internalTrafficPolicy Local; ready endpoints on node worker-2". Where a traffic policy is `Local`, the line ends with the nodes holding a ready endpoint (or "no ready endpoints"), to compare with a caller's node, and `notes` gives what the policy does. Empty when every Service has the defaults; a capture made before 4.7.0 says in `notes` that the fields aren't recorded.
- **`usage`** (`list[ContainerUsage]`): its containers' current usage, as from `get_container_metrics`. When metrics aren't available, `notes` says why.
- **`ingresses`** (`list[str]`): Ingress rules routing to its Services, e.g. "Ingress/shop: shop.example.com/ -> test-service:80 (3 ready)".
- **`network_policies`** (`list[str]`): the NetworkPolicies selecting its pods, combined per direction, since a pod's allowed traffic is the union of every policy selecting it: "ingress: allows all ingress (NetworkPolicy/frontend-block-all-ports, created 5m55s ago)", "egress: not restricted (no NetworkPolicy selects these pods for egress)", or "egress: denies all egress; none allows port 53, so these pods can't look up names (DNS) (NetworkPolicy/deny-all, created 41d2h ago)". Each line is one string, with the policies in the closing parentheses, each with when it was created, separated by "; ": a policy created just before an alert is a recent change. The age is since creation, as in `get_networkpolicy_summaries`, so an edit since then doesn't show. A policy selecting only some of its pods adds "NetworkPolicy/x selects 2 of these 3 pods". When none selects them, the one line "no NetworkPolicy (networking.k8s.io) selects these pods". Empty when the policies weren't recorded or couldn't be read, with a note saying which. Policy kinds installed as custom resources (Cilium, Calico, Antrea, AdminNetworkPolicy) are named in a note: they apply too, and aren't read.
- **`admission_webhooks`** (`list[str]`): the admission webhooks called when its pods are created: rules covering pod CREATE, a namespaceSelector matching the namespace, and an objectSelector that is empty or matches one of its pods (any webhook with an objectSelector, when it has no pods: a validating webhook refusing creates leaves none; the line then says "objectSelector app=cart (no pods to match it against)", or "(not matched: pod labels unknown)" for a capture without pod labels, since such a webhook may not be called at all). One line each, e.g. "MutatingWebhookConfiguration/mem-override: webhook memory.example.com; failurePolicy Fail; objectSelector app=cart; backend webhooks/mem-svc:443/mutate (1 ready)", with the backend's problem in the parentheses when it can't answer, followed by what that does by failurePolicy ("the API server refuses these pod creates", or "pod creates go ahead without it"), and "2 matchConditions (not evaluated)" when it has them. What a webhook's own notes say is on its line, not in `notes`, so with several webhooks each statement names its webhook; rules on unserved resources aren't mentioned (a listed webhook covers pod CREATE, which is always served). The report's read skips the discovery behind `unserved_resources`. When none is, the one line "no admission webhook is called when these pods are created". A mutating webhook's line comes with the note that the API doesn't record what it changed. Empty when webhooks weren't recorded or couldn't be read, with a note saying which, never the "none" line.
- **`notes`** (`list[str]`): including where the event records start ("not necessarily when the problem did"), when the template last changed ("not how long the workload has been healthy"), which pod the containers come from, pods whose logs weren't read, and an exit code / reason disagreement.

Empty fields are left out of the result.

### `get_namespaces`

```python
get_namespaces() -> list[NamespaceSummary]
```

Return a summary of the namespaces for this Kubernetes cluster, similar to that
returned by `kubectl get namespace`.

#### Returns

list of NamespaceSummary
List of namespace summary objects. Each NamespaceSummary has the following fields:

- **`name`** (`str`): Name of the namespace.
- **`status`** (`str`): Status phase of the namespace.
- **`age`** (`datetime.timedelta`): Age of the namespace (current time minus creation timestamp).
- **`labels`** (`Optional[dict[str, str]]`): the namespace's labels, which namespace selectors (webhooks', NetworkPolicy peers') match. Every namespace has `kubernetes.io/metadata.name`. None when a replayed capture made before 4.7.0 didn't record them.

### `get_node_summaries`

```python
get_node_summaries() -> list[NodeSummary]
```

Return a summary of the nodes for this Kubernetes cluster, similar to that
returned by `kubectl get nodes -o wide`.

#### Returns

list of NodeSummary
List of node summary objects. Each NodeSummary has the following fields:

- **`name`** (`str`): Name of the node.
- **`status`** (`str`): Status of the node (Ready, NotReady, etc.).
- **`roles`** (`list[str]`): List of roles for the node (e.g., ['control-plane', 'master']).
- **`age`** (`datetime.timedelta`): Age of the node (current time minus creation timestamp).
- **`version`** (`str`): Kubernetes version running on the node.
- **`internal_ip`** (`Optional[str]`): Internal IP address of the node.
- **`external_ip`** (`Optional[str]`): External IP address of the node (if available).
- **`os_image`** (`Optional[str]`): Operating system image running on the node.
- **`kernel_version`** (`Optional[str]`): Kernel version of the node.
- **`container_runtime`** (`Optional[str]`): Container runtime version on the node.
- **`capacity`** (`dict[str, str]`): Total capacity of the node keyed by resource name (e.g. "cpu", "memory", "ephemeral-storage", "pods"). Empty if unavailable.
- **`allocatable`** (`dict[str, str]`): Resources allocatable to pods (capacity minus system-reserved), keyed by resource name. Empty if unavailable.
- **`conditions`** (`dict[str, str]`): Node conditions keyed by type with their status, e.g. {"Ready": "True", "MemoryPressure": "False", "DiskPressure": "False"}.
- **`conditions_since`** (`dict[str, datetime.timedelta]`): For each condition in `conditions`, the time since its status last changed (the API's lastTransitionTime), e.g. how long the node has been Ready, or how long ago a MemoryPressure episode ended. A condition with no transition time is left out.

  It changes only when the status does. A node or kubelet restart in which the node comes back Ready without having been marked NotReady or Unknown in between does not reset it: on a minikube cluster stopped and started together with its control plane, Ready stayed "True since the node was created" across a reboot. So a long Ready age does not mean the node or its pods have been running that long, and a short one can come from a brief NotReady flap rather than a reboot. To date a node's last start, use its "Starting" or "Rebooted" events (`get_events(involved_kind="Node")`, while the records last), or the `started_at` of containers that start with the node, such as kube-proxy and the kube-system control-plane containers (`get_pod_container_statuses`).
- **`taints`** (`list[str]`): Taints on the node formatted as "key=value:effect" (value omitted when empty).
- **`labels`** (`dict[str, str]`): All labels on the node. Useful for identifying node pool / instance type and spotting version skew across pools.
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_pod_summaries`

```python
get_pod_summaries(namespace: Optional[str] = None) -> list[PodSummary]
```

Retrieves a list of PodSummary objects for pods in a given namespace or all namespaces.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list pods from. If None, lists pods from all namespaces.

#### Returns

list of PodSummary
A list of PodSummary objects, each providing a summary of a pod's status with the following fields:

- **`name`** (`str`): Name of the pod.
- **`namespace`** (`str`): Namespace in which the pod is running.
- **`total_containers`** (`int`): Total number of containers in the pod: app containers plus native sidecars (init containers with `restartPolicy: Always`), as `kubectl get pods` counts them. Init containers that run to completion are not counted.
- **`ready_containers`** (`int`): Number of those containers currently in ready state.
- **`restarts`** (`int`): Total number of restarts for all those containers, sidecars included.
- **`last_restart`** (`Optional[datetime.timedelta]`): Time since a container of this pod last terminated - the most recent last_state.finished_at across its containers - or None if none has. For a container waiting in CrashLoopBackOff this is its last crash, not a restart: it has not been started again yet. Taken from the kubelet's status, so it is current, unlike event records.
- **`age`** (`datetime.timedelta`): Age of the pod (current time minus creation timestamp).
- **`ip`** (`Optional[str]`): Pod IP address (None if not assigned).
- **`node`** (`Optional[str]`): Name of the node where the pod is running (None if not scheduled).
- **`unscheduled`** (`Optional[str]`): For a pod with no node, why: its `PodScheduled` condition's reason and message, e.g. "Unschedulable: 0/3 nodes are available: 3 node(s) didn't match Pod's node affinity/selector.", or "no scheduling decision recorded yet" (`NOT_YET_SCHEDULED`). None once it has a node, and in captures made before 4.1.0.
- **`phase`** (`Optional[str]`): `status.phase` as the API gives it: `Pending` (accepted, but not every container has started: not yet scheduled, or pulling images, or running init containers), `Running` (on a node, with at least one container running or restarting), `Succeeded` (every container exited 0 and won't restart: a finished Job's pod), `Failed` (every container has terminated, at least one in failure or by the system, e.g. an eviction), or `Unknown`. `Running` is not "ready": a running pod's containers may be failing their readiness probes or in CrashLoopBackOff (`ready_containers`). None when the API gave none, and in captures made before 4.8.0.
- **`reason`** (`Optional[str]`): `status.reason` when set, e.g. `Evicted`, `NodeLost`, `UnexpectedAdmissionError`, `Shutdown`; else None.
- **`message`** (`Optional[str]`): `status.message` when set, e.g. "The node was low on resource: memory. ...", at most 200 characters (`POD_MESSAGE_CHARS`), followed by " ..." when it was cut, as a cut log line is; else None.
- **`owner`** (`Optional[str]`): The pod's controlling owner, as "Kind/name" - the object that created and manages it, e.g. "DaemonSet/otel-collector-agent", "StatefulSet/valkey-cart", "Job/backup-29318400". None for a bare pod nobody manages. This is the direct owner only: a Deployment's pods are owned by one of its replica sets ("ReplicaSet/ad-7d9f8c6b5"), whose `owner_deployment` (`get_replicaset_summaries`) names the Deployment; likewise a Job's `owner` names its CronJob. Static (mirror) pods such as the control plane's report "Node/<node name>". Group pods into workloads by this field rather than by stripping name suffixes.
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_pod_container_statuses`

```python
get_pod_container_statuses(pod_name: str, namespace: str = 'default') -> PodContainerStatuses
```

The status of every container in a pod, with init containers kept apart from app
containers.

#### Parameters

- **`pod_name`** (`str`): Name of the pod to retrieve container statuses for.
- **`namespace`** (`str, optional`): Namespace of the pod (default is "default").

#### Returns

`PodContainerStatuses`:

- **`pod_name`**, **`namespace`** (`str`)
- **`containers`** (`list[ContainerStatus]`): the app containers, then any native sidecars (init containers with `restartPolicy: Always`, which run beside the app containers for the pod's life), marked `sidecar: true`. Kubernetes reports sidecars among the init containers; they're listed here because they behave like app containers.
- **`init_containers`** (`Optional[list[ContainerStatus]]`): init containers, which run to completion, in order, before the app containers start. `[]` when the pod has none. None only when replaying a capture that didn't record them, with a note: that is "unknown", not "none". A completed init container's state is Terminated with exit code 0; that is not a crash.
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

Raises `K8sApiError` when the pod doesn't exist.

Each ContainerStatus has the following fields:

- **`pod_name`** (`str`): Name of the pod.
- **`namespace`** (`str`): Namespace of the pod.
- **`container_name`** (`str`): Name of the container.
- **`image`** (`str`): Image name.
- **`ready`** (`bool`): Whether the container is currently passing its readiness check. The value will change as readiness probes keep executing.
- **`restart_count`** (`int`): Number of times the container has restarted.
- **`started`** (`Optional[bool]`): Started indicates whether the container has finished its postStart lifecycle hook and passed its startup probe.
- **`stop_signal`** (`Optional[str]`): Stop signal for the container.
- **`state`** (`Optional[ContainerState]`): Current state of the container.
- **`last_state`** (`Optional[ContainerState]`): Last state of the container. When Terminated, ``ran_for`` is how long that instance ran (``finished_at - started_at``). An instance that never started (reason `StartError`: the runtime couldn't run it) has no `started_at` or `ran_for`; the API reports its start as 1970-01-01. It is not the restart interval, which adds the back-off named in a Waiting ``state``'s message, and it is not how much time the container's log covers: a process can stop logging long before it is killed.
- **`volume_mounts`** (`list[VolumeMountStatus]`): Status of volume mounts for the container
- **`resource_requests`** (`dict[str, str]`): Describes the minimum amount of compute resources required. If Requests is omitted for a container, it defaults to Limits if that is explicitly specified, otherwise to an implementation-defined value. Requests cannot exceed Limits.
- **`resource_limits`** (`dict[str, str]`): Describes the maximum amount of compute resources allowed.

  Both are the resources applied to the container. The status reports them only with in-place resize (`InPlacePodVerticalScaling`, on by default from Kubernetes 1.33). When it doesn't, they come from the pod spec's container, which can't have changed since the container was created. When the status does report them, they're used: after a resize they're what's applied, while the spec holds what was asked for. Replay applies the same rule to the captured spec, so captures from older clusters read correctly.
- **`allocated_resources`** (`dict[str, str]`): Compute resources allocated for this container by the node. Reported only with in-place resize: empty means not reported, not none.
- **`sidecar`** (`bool`): True for a native sidecar.
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_pod_events`

```python
get_pod_events(pod_name: str, namespace: str = 'default') -> list[EventSummary]
```

Get events for a specific Kubernetes pod. This is equivalent to the kubectl command:
`kubectl get events -n NAMESPACE --field-selector involvedObject.name=POD_NAME,involvedObject.kind=Pod`

#### Parameters

- **`pod_name`** (`str`): Name of the pod to retrieve events for.
- **`namespace`** (`str, optional`): Namespace of the pod (default is "default").

#### Returns

list of EventSummary
List of events associated with the specified pod. Each EventSummary has the following fields:

- **`last_seen`** (`Optional[datetime.timedelta]`): Time since the most recent occurrence of the event (if available).
- **`first_seen`** (`Optional[datetime.timedelta]`): Time since the first occurrence combined into this record (if available).
- **`count`** (`Optional[int]`): How many occurrences Kubernetes combined into this record: repeats of the same event on the same object are counted in one record rather than listed separately. The count covers first_seen to last_seen, not the object's lifetime - a record that stops repeating expires (after the API server's `--event-ttl`: 1h by default, but clusters vary and the API doesn't report it), and a later repeat starts a new one. For a crash-looping container, count the "Created" or "Started" events to get restarts. "BackOff" is emitted repeatedly while the kubelet waits to restart, so its count is several times the number of restarts. count divided by (first_seen - last_seen) is the average rate over that window, not the current back-off.

  A record can lag behind what it counts. By default the kubelet writes at most one event update per object and event type ("Normal" or "Warning") every 5 minutes, once a burst of 25 is used up; occurrences in between are counted but only written with the next update, which then jumps by several at once. So count and last_seen describe the most recent *written* occurrence and can trail reality by several occurrences and tens of minutes. They lag together, so the rate above still holds, but last_seen is not the time of the last restart: for that, use the container status (last_state.finished_at, state.started_at from get_pod_container_statuses) or PodSummary.last_restart, which come from the kubelet's status rather than from events. "Pulled", "Created" and "Started" share one write budget, so their counts for the same restarts can differ by a few; don't compare counts across reasons.
- **`type`** (`str`): Type of the event.
- **`reason`** (`str`): Reason for the event.
- **`object`** (`str`): The object this event applies to.
- **`message`** (`str`): Message describing the event.
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_pod_spec`

```python
get_pod_spec(pod_name: str, namespace: str = 'default') -> dict[str, Any]
```

Retrieves the spec for a given pod in a specific namespace.

#### Parameters

- **`pod_name`** (`str`): The name of the pod.
- **`namespace`** (`str`): The namespace the pod belongs to (defaults to "default").

#### Returns

dict[str, Any]
The pod's spec object, containing its desired state. It is converted
from a V1PodSpec to a dictionary. Key fields include:

- **`containers`** (`list of kubernetes.client.V1Container`): List of containers belonging to the pod. Each container defines its image, ports, environment variables, resource requests/limits, etc.
- **`init_containers`** (`list of kubernetes.client.V1Container, optional`): List of initialization containers belonging to the pod.
- **`volumes`** (`list of kubernetes.client.V1Volume, optional`): List of volumes mounted in the pod and the sources available for the containers.
- **`node_selector`** (`dict, optional`): A selector which must be true for the pod to fit on a node. Keys and values are strings.
- **`restart_policy`** (`str`): Restart policy for all containers within the pod. Common values are "Always", "OnFailure", "Never".
- **`service_account_name`** (`str, optional`): Service account name in the namespace that the pod will use to access the Kubernetes API.
- **`dns_policy`** (`str`): DNS policy for the pod. Common values are "ClusterFirst", "Default".
- **`priority_class_name`** (`str, optional`): If specified, indicates the pod's priority_class via its name.
- **`node_name`** (`str, optional`): NodeName is a request to schedule this pod onto a specific node.

### `get_logs_for_pod_and_container`

```python
get_logs_for_pod_and_container(pod_name: str, namespace: str = 'default', container_name: Optional[str] = None, tail: Optional[int] = None, since_seconds: Optional[int] = None, previous: bool = False) -> Optional[str]
```

Retrieves logs from a Kubernetes pod and container.

The log may begin with lines starting `[k8stools] note: `, added by the tool rather than the container; see [Notes in results](#notes-in-results).

Replaying a capture imported from an ITBench-Lite snapshot (`k8s-capture-state --from-itbench`), the lines are the service's OpenTelemetry log records, not the container's output, and a note says so: `These lines are the OpenTelemetry log records the service exported (imported from an ITBench snapshot), not the container's stdout/stderr, which wasn't recorded: a stack trace or error the process printed directly may be missing.` Each line is the record's time, its severity, its body and the attributes the body doesn't show.

#### Parameters

- **`pod_name`** (`str`): The name of the pod.
- **`namespace`** (`str`): The namespace of the pod.
- **`container_name`** (`str, optional`): The name of the container within the pod. If None, defaults to the first container.
- **`tail`** (`int, optional`): Number of lines to return from the end of the log. If None, defaults to the last 1000 lines. Pass a larger value to retrieve more history, or a small value for a bounded recent slice.
- **`since_seconds`** (`int, optional`): If set, only return logs newer than this many seconds. Combines with `tail` (both limits apply).
- **`previous`** (`bool, default False`): If True, return logs from the *previous* terminated instance of the container instead of the current one. Indispensable for crashloop analysis, where the current instance's logs are empty or post-restart. Fails if there is no previous instance.

  Three Kubernetes behaviors make `previous=True` look as though it were ignored or broken; none is a fault in this tool, and all are worth knowing before drawing a conclusion from the output:

  - While a container sits in CrashLoopBackOff there is no running instance, so the kubelet serves the most recently *terminated* one for `previous=False` as well - both calls then return the same text. Check the container's state with `get_pod_container_statuses` before concluding the flag had no effect.
  - A restart between two calls shifts the window: the instance that was current becomes the previous one, so a container crash-looping every few seconds can legitimately return identical bytes for both. Compare the log timestamps, not just the flag.
  - Once the previous instance's log file has been reclaimed, the API answers 200 with the text `unable to retrieve container logs for <id>` - a successful call whose body is an error message. This tool raises `K8sLogReclaimed` instead of returning that text.

  Only the single most recent terminated instance is retained by the kubelet; there is no way to reach further back than one.

#### Returns

str: The log content as text, with real newlines. An empty string if the
container has produced no log output (never None).

### `get_log_pattern_summary`

```python
get_log_pattern_summary(pod_name: str, namespace: str = 'default', container_name: Optional[str] = None, pattern: Optional[str] = None, previous: bool = False, bucket_seconds: int = 60, max_samples: int = 5) -> LogPatternSummary
```

Where a pattern occurs across a container instance's whole log, in a result whose
size doesn't depend on the log's (#34). Answers "did these errors start, or get
worse, when X changed?", which a tail can't: a busy proxy's default 1000-line
tail covers about 90 seconds.

The logs API has no server-side search, so the tool fetches what the kubelet
holds for that instance and searches it in the tool. The kubelet serves only its
current log file, which it rotates at `containerLogMaxSize` (10 MiB by default),
so "whole log" means what is still retained. The search covers at most
16 MiB (`WHOLE_LOG_BYTES`): of a longer log (a runtime that doesn't rotate, like
minikube's docker, keeps weeks of an apiserver's log) the newest 16 MiB are
searched, with `log_starts` giving where the log began and a note saying so.

Times are the kubelet's timestamps on each line, not times an application writes
in its message. On replay those move with every other time the replay returns
(event times, ages), so buckets compare directly with when a policy or rollout
happened; times inside messages stay as recorded, and show in `samples`.

Replaying a capture, the search covers the lines the capture recorded: each log's
last 1000 lines unless captured with `--max-log-lines`, up to 16 MiB of each.
Captures since 4.6.0 record where each log began, so the result gives
`log_starts` with a note when the capture cut it; for older captures a note says
the start isn't known. Since 4.6.1 that note also says which limit cut it: "The
capture kept each log's last N lines (--max-log-lines)" or "The capture kept this
log's newest 16 MiB, fewer lines than its --max-log-lines N" (`NOTE_CAPTURE_KEPT_LINES`,
`NOTE_CAPTURE_KEPT_BYTES`); the log tool's note does the same. ITBench imports hold
the current instance's OTel records up to the pull, within the same limits.

#### Parameters

- **`pod_name`**, **`namespace`**: the pod.
- **`container_name`**: defaults to the first container.
- **`pattern`**: a regular expression, matched case-insensitively (a plain substring if it isn't a valid regex). Omitted, every line counts, which gives the log's volume over time.
- **`previous`**: the previous, terminated instance (see `get_logs_for_pod_and_container`).
- **`bucket_seconds`**: bucket width, default 60. Widened, with a note, to keep at most 60 buckets (`LOG_MAX_BUCKETS`).
- **`max_samples`**: matching lines to return, at most 100; default 5.

#### Returns

`LogPatternSummary`:

- **`pod`**, **`container`**, **`previous`**, **`pattern`**
- **`lines`** (`int`): lines searched.
- **`first_line`**, **`last_line`** (`datetime`): the timestamps on the first and last line searched: how far back the search went.
- **`log_starts`** (`datetime`): where the log began when that is before `first_line`: lines not searched, because the log is past the 16 MiB cap or (on replay) the capture didn't record them. A note says which. Omitted otherwise.
- **`instance_started`** (`datetime`): when the instance that wrote the log started. When the log starts more than a minute later, a note says so: the kubelet rotated earlier lines away, or the container wrote none until then, and the API doesn't say which. For an ITBench import the note says instead that the snapshot holds no earlier records (none were collected, or the service exported none).
- **`matches`** (`int`): matching lines; **`first_match`**, **`last_match`** (`datetime`).
- **`bucket_seconds`** (`int`): the width used.
- **`buckets`** (`list[str]`): `"<start> <matches>/<lines>"` per bucket, in UTC, from `first_line` to `last_line`, aligned to multiples of the width (e.g. `"17:43 1/640"`). A run of buckets with no match is one entry, `"17:48 to 17:54 0/3200"` (end exclusive), so a gap shows without 60 lines of zeros. Times are `HH:MM` (`HH:MM:SS` for widths under a minute) when the log is within one UTC day, else `MM-DDTHH:MM`; `first_line` gives the date. Empty when no line has a timestamp, with a note.
- **`samples`** (`list[str]`): matching lines: all of them, or the first, the last, and evenly spaced between. A line longer than 300 characters keeps its timestamp and a window around its first match (`<timestamp> ... <text around the match> ...`), so the sample shows what matched.
- **`notes`** (`list[str]`): that a waiting container's log is its last instance's, the 16 MiB cap, the capture's extent, a widened bucket, the OTel source of an ITBench import's lines.

When the instance's log file is gone, raises `K8sLogReclaimed`; a log a replayed capture didn't record raises `K8sNotRecorded`.

Empty fields are left out of the result.

### `get_deployment_summaries`

```python
get_deployment_summaries(namespace: Optional[str] = None) -> list[DeploymentSummary]
```

Retrieves a list of DeploymentSummary objects for deployments in a given namespace or all namespaces.
Similar to `kubectl get deployements`.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list deployments from. If None, lists deployments from all namespaces.

#### Returns

list of DeploymentSummary
A list of DeploymentSummary objects, each providing a summary of a deployment's status with the following fields:

- **`name`** (`str`): Name of the deployment.
- **`namespace`** (`str`): Namespace in which the deployment is running.
- **`total_replicas`** (`int`): Total number of replicas desired for this deployment.
- **`ready_replicas`** (`int`): Number of replicas that are currently ready.
- **`up_to_date_replicas`** (`int`): Number of replicas that are up to date.
- **`available_replicas`** (`int`): Number of replicas that are available.
- **`age`** (`datetime.timedelta`): Age of the deployment (current time minus creation timestamp).
- **`conditions`** (`Optional[list[ResourceCondition]]`): Its status conditions, each with `type`, `status`, `reason`, `message` and `since` (time since its status last changed): `Available`; `Progressing` (`True` while a rollout progresses or once it completed, `False` with reason `ProgressDeadlineExceeded` when it stopped progressing); `ReplicaFailure` (`True` when pods couldn't be created, e.g. `FailedCreate` from a ResourceQuota). Mid-rollout `ready_replicas` counts the old revision's pods too, so these say whether the rollout itself is moving. None when a replayed capture didn't record them (made before 4.1.0).
- **`strategy_type`** (`Optional[str]`): `RollingUpdate` or `Recreate`.
- **`max_unavailable`**, **`max_surge`** (`Optional[int | str]`): as the spec gives them, a pod count or a percent ("25%"); None for `Recreate`.
- **`min_ready_seconds`** (`Optional[int]`): how long a new pod must be ready before it counts as available (0 by default).
- **`progress_deadline_seconds`** (`Optional[int]`): how long a rollout may make no progress before `Progressing=False` (600 by default).
- **`revision_history_limit`** (`Optional[int]`): how many old ReplicaSets are kept to roll back to (10 by default).
- **`notes`** (`list[str]`): when an update may take every replica out of service (`Recreate`, or `maxUnavailable` resolving to at least `total_replicas`); see [Notes in results](#notes-in-results).

The strategy fields are None when a replayed capture didn't record them (made before 4.7.0), with a note: unknown, not the defaults. `get_workload_report` states the strategy with what it resolves to.

### `get_replicaset_summaries`

```python
get_replicaset_summaries(namespace: Optional[str] = None, deployment: Optional[str] = None) -> list[ReplicaSetSummary]
```

Retrieves a list of ReplicaSetSummary objects, similar to `kubectl get replicasets`
but including each replica set's deployment revision and container images.

A Deployment's replica sets are its revision history: every update to a Deployment
creates a new replica set carrying that revision's pod template, and older replica
sets are retained (scaled to zero). Listing them for one deployment therefore shows
when it last changed and what its image was at each revision - which is how you
answer "did something change recently?" without access to deployment tooling or
version control.

Results are grouped by namespace and owning deployment, and within each
deployment sorted by revision, oldest first. So when filtered to a single
deployment, the last entry is that deployment's current revision.

Replica sets with no revision (see `revision` below) sort *first*, ahead of
revision 1, rather than being dropped. They have no place in any deployment's
history, so they are listed before it rather than appended to it. In practice
they are only visible in an unfiltered listing: a replica set without a
revision has no owning deployment either, so passing `deployment` filters them
out, and the "last entry is the current revision" guarantee above is unaffected.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list replica sets from. If None, lists from all namespaces.
- **`deployment`** (`Optional[str], default=None`): If given, return only replica sets owned by this deployment. This is the common case: one deployment's revision history.

#### Returns

list of ReplicaSetSummary
A list of ReplicaSetSummary objects with the following fields:

- **`name`** (`str`): Name of the replica set.
- **`namespace`** (`str`): Namespace in which the replica set is defined.
- **`owner_deployment`** (`Optional[str]`): Name of the Deployment that owns this replica set, or None if it is standalone (not managed by a Deployment).
- **`revision`** (`Optional[int]`): The deployment revision this replica set represents, taken from the `deployment.kubernetes.io/revision` annotation. None when that annotation is absent, which means no Deployment created this replica set - only the Deployment controller writes it. A hand-written replica set, or one created by another controller, therefore has no revision (and no `owner_deployment`), and appears in neither `kubectl rollout history` nor a `deployment`-filtered call here. Also None if the annotation is present but not an integer.
- **`desired_replicas`** (`int`): Replicas desired for this replica set. Old revisions are scaled to 0.
- **`current_replicas`** (`int`): Replicas currently running.
- **`ready_replicas`** (`int`): Replicas currently ready.
- **`images`** (`list[str]`): Container images in this revision's pod template, in container order. Comparing this across revisions shows what an upgrade changed.
- **`age`** (`datetime.timedelta`): Age of the replica set (current time minus creation timestamp). For the newest revision this is usually how long ago the deployment last changed - but not after a rollback, or a return to an identical earlier template, which re-activate an existing replica set under a new revision number; `get_workload_history` flags those as reused.

### `get_workload_history`

```python
get_workload_history(name: str, namespace: str = 'default', kind: str = 'Deployment') -> WorkloadHistory
```

What changed in a workload, and when: its retained pod-template revisions,
newest first, each compared with the one before it, plus the ConfigMaps and
Secrets its pod template refers to. Ask early in an investigation: a recent
change is the first suspect, and a workload unchanged for months is a
finding too.

#### Parameters

- **`name`** (`str`): Name of the workload.
- **`namespace`** (`str, default="default"`): Namespace of the workload.
- **`kind`** (`str, default="Deployment"`): "Deployment", "StatefulSet" or "DaemonSet". A Deployment's revisions are its ReplicaSets; a StatefulSet's or DaemonSet's are its ControllerRevisions.

#### Returns

WorkloadHistory

- **`kind, name, namespace`** (`str`): The workload.
- **`revisions`** (`list[WorkloadRevision]`): Retained revisions, newest first. Each has
  - **`revision`** (`Optional[int]`): Revision number.
  - **`source`** (`str`): "ReplicaSet/<name>" or "ControllerRevision/<name>".
  - **`age`** (`datetime.timedelta`): Time since that ReplicaSet or ControllerRevision was created. This is when the revision first went live, unless `reused` is true.
  - **`current`** (`bool`): True for the revision the workload runs now (the highest number).
  - **`reused`** (`bool`): True if a rollback, or a return to an identical earlier template, re-activated this ReplicaSet under a new revision number. It went live later than its age says. Deployments only.
  - **`images`** (`list[str]`): Container images, in container order.
  - **`compared_with`** (`Optional[int]`): The previous retained revision, which `changes` are relative to; None for the oldest retained revision.
  - **`changes`** (`list[TemplateChange]`): What differs from that revision, each with `field`, `change` ("added", "removed", "changed") and, where shown, `before`/`after`. Compared per container (matched by name): image, resource requests and limits, command, args, probes, env vars (by name; values are never shown), envFrom, volume mounts; and for the pod: volumes, node selector, tolerations. Any other field that changed is named, with values only if they are plain scalars.
  - **`metadata_changes`** (`list[TemplateChange]`): Pod-template label and annotation changes, kept apart because tools like Helm change them on every upgrade (e.g. a chart version label). A changed "checksum/config"-style annotation often means the chart's config changed.
  - **`rollout_restart`** (`bool`): True if the kubectl.kubernetes.io/restartedAt annotation changed: a `kubectl rollout restart`, which changes nothing else.
- **`config`** (`list[ConfigReference]`): Each ConfigMap and Secret the current template names: kind, name, used_as ("env", "envFrom", "volume", "volume (subPath)", "imagePullSecrets"). For ConfigMaps also exists, age and last_written (time since its latest write by anyone, from managedFields - including label-only writes, so it does not prove the data changed). Secrets are never read: no time, and their changes are not visible here.

  How a ConfigMap change reaches a running pod: env and envFrom values are read only when a container starts, so a later write takes effect at the next restart; a mounted volume is refreshed within about a minute, except a subPath mount, which never is. Compare last_written with the containers' started_at (`get_pod_container_statuses`).
- **`complete`** (`bool`): False when replayed from a capture that predates this tool: revisions then come from its ReplicaSet records and show only image changes.
- **`limits`** (`list[str]`): What this history cannot show. It never sees changes made outside the pod template, such as replica counts or a feature-flag toggle.

### `get_service_summaries`

```python
get_service_summaries(namespace: Optional[str] = None) -> list[ServiceSummary]
```

Retrieves a list of ServiceSummary objects for services in a given namespace or all namespaces.
Similar to `kubectl get services`.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list services from. If None, lists services from all namespaces.

#### Returns

list of ServiceSummary
A list of ServiceSummary objects, each providing a summary of a service's status with the following fields:

- **`name`** (`str`): Name of the service.
- **`namespace`** (`str`): Namespace in which the service is running.
- **`type`** (`str`): Type of the service (ClusterIP, NodePort, LoadBalancer, ExternalName).
- **`cluster_ip`** (`Optional[str]`): Cluster IP address assigned to the service (None for ExternalName services).
- **`external_ip`** (`Optional[str]`): External IP address if applicable (for LoadBalancer services).
- **`ports`** (`list[PortInfo]`): List of ports (and their protocols) exposed by the service.
- **`age`** (`datetime.timedelta`): Age of the service (current time minus creation timestamp).
- **`selector`** (`dict[str, str]`): The label selector the service uses to choose backing pods. Empty for services without a selector (e.g. ExternalName, or manually managed Endpoints).
- **`labels`** (`dict[str, str]`): Labels on the service object.
- **`annotations`** (`dict[str, str]`): Annotations on the service object.
- **`ready_endpoints`**, **`not_ready_endpoints`** (`Optional[int]`): its ready and not-ready backends, from `get_endpoint_summaries`. 0 for a Service whose selector matches no pods. None when unknown: an ExternalName Service, EndpointSlices not readable with the server's permissions, or a capture taken before 3.0.0.
- **`internal_traffic_policy`** (`Optional[str]`): `Cluster` (the default) or `Local`: traffic from inside the cluster goes only to endpoints on the caller's own node, and a caller on a node with none gets no answer. None for an ExternalName Service. kube-proxy doesn't proxy a headless Service (`cluster_ip` None), so there the policy has no effect: no note, and the workload report doesn't list it.
- **`external_traffic_policy`** (`Optional[str]`): `Cluster` (the default) or `Local`, for NodePort and LoadBalancer Services: traffic from outside goes only to endpoints on the node it reaches, keeping the client's source IP. None for other types.
- **`session_affinity`** (`Optional[str]`): Kubernetes' `None` (the default) or `ClientIP`: each client sticks to one backend.
- **`traffic_distribution`** (`Optional[str]`): e.g. `PreferClose`; None when unset.
- **`publish_not_ready_addresses`** (`Optional[bool]`): not-ready pods are endpoints too.
- **`notes`** (`list[str]`): what a `Local` policy does; see [Notes in results](#notes-in-results).

The routing fields are None when a replayed capture didn't record them (made before 4.7.0), with a note: unknown, not the defaults. `get_workload_report` lists the ones that aren't the defaults for a workload's Services.


### `get_endpoint_summaries`

```python
get_endpoint_summaries(namespace: Optional[str] = None) -> list[EndpointSummary]
```

Each Service's backends, from its EndpointSlices (`discovery.k8s.io/v1`, the
current API; core `v1 Endpoints` is deprecated and has no per-address state).
Answers "does this Service have anywhere to send traffic?", which the selector in
`get_service_summaries` can't on its own.

Slices are grouped by their `kubernetes.io/service-name` label (a slice without
one is listed under its own name), and a pod listed in two slices, as for a
dual-stack Service with one slice per IP family, is counted once.

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

list of EndpointSummary, each with:

- **`service`**, **`namespace`** (`str`)
- **`ports`** (`list[PortInfo]`): the endpoint ports, the pods' target ports rather than the Service's own.
- **`addresses`** (`list[EndpointAddress]`): one per backend:
  - **`ip`**: its first address.
  - **`ready`**: ready to receive traffic. An unset condition means ready, as the API defines.
  - **`serving`**: serving even if terminating; unset takes `ready`'s value.
  - **`terminating`**
  - **`pod`**: the backing pod's name, when the endpoint targets a pod.
  - **`node`**
- **`ready`**, **`not_ready`**, **`terminating`** (`int`): counts. A terminating endpoint counts as terminating, not as not ready.
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

### `get_ingress_summaries`

```python
get_ingress_summaries(namespace: Optional[str] = None) -> list[IngressSummary]
```

Ingresses (`networking.k8s.io/v1`), like `kubectl get ingress` and `describe`,
with each rule's backend resolved against the namespace's Services. A rule whose
Service or port doesn't exist is the most common Ingress mistake, and this shows
it directly instead of leaving it to be inferred from 503s. Gateway API routes
(`HTTPRoute`) aren't covered.

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

list of IngressSummary, each with:

- **`name`**, **`namespace`**
- **`ingress_class`** (`Optional[str]`): `spec.ingressClassName`, or the older `kubernetes.io/ingress.class` annotation.
- **`rules`** (`list[IngressRule]`): one per host and path:
  - **`host`**: None means any host.
  - **`path`**, **`path_type`**
  - **`service`**, **`port`**: the backend Service, and its port as written, a number or a port name.
  - **`resource`**: a resource backend, as "Kind/name", instead of a Service.
  - **`backend_problem`**: why the backend doesn't resolve, e.g. "Service 'legacy' not found" or "Service 'ad' has no port 9555"; None when it resolves.
  - **`backend_ready`**: the backend Service's ready endpoints, from `get_endpoint_summaries`; None when unknown.
- **`default_backend`** (`Optional[IngressRule]`): the backend for requests no rule matches, resolved the same way.
- **`tls`** (`list[IngressTLS]`): `hosts`, and `secret_name`: the certificate's Secret by name only; its contents are never read.
- **`load_balancer`** (`list[str]`): load-balancer IPs or hostnames.
- **`labels`**, **`annotations`**, **`age`**
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

### `get_networkpolicy_summaries`

```python
get_networkpolicy_summaries(namespace: Optional[str] = None) -> list[NetworkPolicySummary]
```

NetworkPolicies (`networking.k8s.io/v1`), with the pods each selects and a plain
statement of what it allows in each direction it restricts. A policy's name
says nothing reliable about what it does: ITBench-Lite Scenario-31's
`frontend-block-all-ports` is `ingress: [{}]`, which allows every source on every
port. The statements follow the API's rules, including the ones most often
misread:

- **Default `policyTypes`.** Omitted, Ingress is always restricted, and Egress only when the policy has egress rules. A policy with neither field set denies all ingress.
- **A rule with no peers allows any peer, and one with no ports any port.** `ingress: [{}]` allows all ingress; `ingress: []` (or none) denies all.
- **`podSelector: {}` in a peer is every pod in the policy's namespace**, not everyone: other namespaces and anything outside the cluster are not allowed. `namespaceSelector: {}` is every pod in every namespace, still nothing outside the cluster.
- **One peer with both a pod and a namespace selector means pods matching both**; two peers (two list items) mean either.
- **Policies add up.** A pod selected by any policy for a direction gets only what some rule of some selecting policy allows; one policy allowing all outweighs any number denying.

What no statement here can show:

- **Enforcement.** A NetworkPolicy has no effect unless the cluster's network plugin implements it, and the API doesn't say whether it does.
- **Both ends.** A connection needs the client's egress and the server's ingress both allowed. Replies on an allowed connection always pass.
- **Other policy kinds.** Cilium's and Calico's policies, Antrea's, and AdminNetworkPolicy (`policy.networking.k8s.io`, which takes precedence over NetworkPolicy) are custom resources and aren't read; `get_workload_report` names the ones installed.
- **Traffic from the node** (e.g. kubelet probes) and **`ipBlock` matching pod IPs** are up to the network plugin.

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

list of NetworkPolicySummary, each with:

- **`name`**, **`namespace`**, **`age`**
- **`pod_selector`** (`str`): the pods it applies to, as a label selector in kubectl syntax ("app=web,tier in (a,b)", "!canary"); "" selects every pod.
- **`selected_pods`** (`list[str]`): the namespace's pods it selects now. Pods on the host network are left out: policies don't apply to them.
- **`policy_types`** (`list[str]`): the directions it restricts, with the default above applied.
- **`ingress`**, **`egress`** (`list[NetworkPolicyRule]`): its rules, each with:
  - **`peers`** (`list[NetworkPolicyPeer]`): any of which may match; `[]` means any peer. A peer has `pod_selector` and `namespace_selector` (selectors as above, None when not set; both set means both must match), or `ip_block` ("10.0.0.0/8 except 10.1.0.0/16").
  - **`ports`** (`list[NetworkPolicyPort]`): `protocol` (TCP by default), `port` (a number or a container port name; None for every port of the protocol) and `end_port`; `[]` means every port.
- **`ingress_effect`**, **`egress_effect`** (`Optional[str]`): what it allows, from its rules alone: "allows all ingress", "denies all egress", or "allows ingress only from pods with app=frontend-proxy in this namespace on TCP 8080; or from addresses in 10.0.0.0/8 on any port". None for a direction it doesn't restrict. A namespace selector on the name label every namespace has reads "namespace ingress-nginx". Worked out each time it's read, so a capture replays it as a live call would.
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

### `get_quota_summaries`

```python
get_quota_summaries(namespace: Optional[str] = None) -> QuotaSummaries
```

The ResourceQuotas and LimitRanges of a namespace, or of all of them. A quota
at its limit makes the API refuse any object that would add to it: a
Deployment's ReplicaSet reports `FailedCreate` and the pods never exist, so
nothing fails that another tool would show. A LimitRange fills in requests and
limits for containers that set none, and refuses pods outside its bounds.

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

QuotaSummaries, with:

- **`resource_quotas`** (`Optional[list[ResourceQuotaSummary]]`): None when unknown: live, the role may not list them; in replay, the capture doesn't record them (a capture before 4.7.0, or an ITBench pull with no quotas). Each with:
  - **`name`**, **`namespace`**, **`age`**
  - **`scopes`** (`list[str]`): which objects it counts ("BestEffort", "NotTerminating", ...); `[]` for all.
  - **`scope_selector`** (`Optional[str]`): e.g. "PriorityClass In (high)".
  - **`resources`** (`list[QuotaResource]`): per limited resource, `resource` (e.g. "limits.memory", "pods"), `hard` and `used` as the API states them, and `percent` (used / hard, rounded down; None when either is unknown, or hard is 0). `used` is None until the quota controller has counted.
  - **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).
- **`limit_ranges`** (`Optional[list[LimitRangeSummary]]`): None as above. Each with `name`, `namespace`, `age`, and `limits`: per entry, `type` ("Container", "Pod", "PersistentVolumeClaim"), `default` (limits given to a container that sets none), `default_request`, `min`, `max` and `max_limit_request_ratio`.
- **`forbidden`** (`list[str]`): live, the half the role may not list ("ResourceQuotas" or "LimitRanges"). A role that may list only one gets that half; neither raises `K8sForbidden`.
- **`notes`** (`list[str]`): says which half is unknown, and why: not readable with these credentials, or not recorded by the capture.

### `get_webhook_configurations`

```python
get_webhook_configurations(namespace: Optional[str] = None) -> WebhookConfigurations
```

The cluster's admission webhooks: every webhook of every
MutatingWebhookConfiguration and ValidatingWebhookConfiguration, with what
decides whether the API server calls it and whether its backend can answer. A
mutating webhook can change an object as it is created, so a pod can differ from
its workload's template with nothing else recording why (SREGym's fault: a
webhook setting the first container's memory to 16Mi under a template asking for
128Mi/256Mi). A validating webhook can refuse it: the controller then reports
`FailedCreate`, and the pod never exists.

A cluster may carry several webhooks with the same backend and selectors that
differ only in what makes them fire, so the fields that make one inert are all
here:

- **Rules.** A webhook is called only for the operations and resources its rules name. A rule naming a resource the API server doesn't serve (a custom resource whose CRD isn't installed) matches nothing: `unserved_resources` names those, from discovery.
- **Selectors.** The namespaceSelector is matched against the labels of the request's namespace, the objectSelector against the object's labels. With `namespace`, the first is evaluated (webhooks it rejects are named in `left_out`), and an objectSelector of a webhook covering pods is matched to the namespace's current pods (`object_selector_pods`). A new pod is matched by its own labels, which a workload's pods share.
- **matchConditions** (CEL) are shown and not evaluated.
- **The backend.** For a Service backend, whether the Service exists, has the port, and has ready endpoints. With `failurePolicy: Fail` (the default), a backend that can't answer makes the API server refuse every request the rules match.

Not shown: the CA bundle, and what a mutating webhook would change (the API doesn't record it). ValidatingAdmissionPolicies and MutatingAdmissionPolicies (CEL policies in the same API group) can also refuse or change objects, and aren't read.

#### Parameters

- **`namespace`** (`Optional[str]`): keep only the webhooks whose namespaceSelector matches this namespace's labels, and match objectSelectors to its pods. A namespace that doesn't exist raises an error. All webhooks if omitted.

#### Returns

WebhookConfigurations, with:

- **`namespace`** (`Optional[str]`): the namespace asked about.
- **`namespace_labels`** (`Optional[dict[str, str]]`): the labels the namespaceSelectors were matched against. None when no namespace was given, or its labels aren't known (the role may not read the namespace, or a capture before 4.7.0 didn't record them): then nothing is left out, and a note says so.
- **`mutating`**, **`validating`** (`Optional[list[WebhookSummary]]`): None when unknown: live, the role may not list that kind; in replay, the capture doesn't record it. Each WebhookSummary has:
  - **`configuration`** (`str`): the configuration it belongs to; **`name`** (`str`): the webhook's own name; **`age`**: the configuration's.
  - **`rules`** (`list[WebhookRule]`): each with `operations` ("CREATE", "UPDATE", "DELETE", "CONNECT", "*"), `api_groups` ("" for the core group), `api_versions`, `resources` ("pods", "pods/status", "*" for every resource, "*/*" with subresources) and `scope` ("Namespaced", "Cluster", "*").
  - **`namespace_selector`**, **`object_selector`** (`str`): label selectors in kubectl syntax; "" matches everything.
  - **`match_conditions`** (`list[str]`): "name: expression".
  - **`failure_policy`** (`str`): "Fail" (the default) or "Ignore". **`match_policy`**, **`side_effects`**, **`timeout_seconds`** as the API gives them.
  - **`reinvocation_policy`** (`Optional[str]`): mutating only, "Never" (the default) or "IfNeeded"; None for validating.
  - **`service`** (`Optional[str]`): the backend Service as "namespace/name:port" and its path (port 443 when unset), or **`url`** (`Optional[str]`).
  - **`backend_ready`** (`Optional[int]`): the Service's ready endpoints; None for a URL, or when unknown (the Services couldn't be read).
  - **`backend_problem`** (`Optional[str]`): "Service webhooks/mem-svc not found", "Service webhooks/mem-svc has no port 443", or "no ready endpoints". In a capture, as the capture saw it.
  - **`unserved_resources`** (`Optional[list[str]]`): resources its rules name that the API server doesn't serve, e.g. "widgets.example.com"; None when discovery failed, and in an ITBench import (a pull's discovery serves only the kinds it pulled, so any other resource would read as unserved).
  - **`object_selector_pods`** (`Optional[list[str]]`): with `namespace`, for a webhook with an objectSelector whose rules cover pods: the namespace's pods it matches now. None otherwise (no objectSelector matches every pod).
  - **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).
- **`left_out`** (`list[str]`): with `namespace`, the webhooks whose namespaceSelector doesn't match it, e.g. "MutatingWebhookConfiguration/x: webhook y (namespaceSelector env=prod)".
- **`forbidden`** (`list[str]`): live, the kind the role may not list. A role that may list only one gets that one; neither raises `K8sForbidden`.
- **`notes`** (`list[str]`): which kind is unknown and why, unknown namespace labels, and, when a mutating webhook is listed, that the API doesn't record what it changed.

### `get_configmap_summaries`

```python
get_configmap_summaries(namespace: Optional[str] = None) -> list[ConfigMapSummary]
```

Retrieves a list of ConfigMapSummary objects for ConfigMaps in a given namespace
or all namespaces, similar to `kubectl get configmaps`.

Note that this returns only summary metadata (not the ConfigMap contents); use
`get_configmap` to read the actual data map.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list ConfigMaps from. If None, lists ConfigMaps from all namespaces.

#### Returns

list of ConfigMapSummary
A list of ConfigMapSummary objects, each with the following fields:

- **`name`** (`str`): Name of the ConfigMap.
- **`namespace`** (`str`): Namespace in which the ConfigMap lives.
- **`key_count`** (`int`): Number of keys across `data` and `binary_data`.
- **`data_size`** (`int`): Approximate total size in bytes of all values.
- **`age`** (`datetime.timedelta`): Age of the ConfigMap (current time minus creation timestamp).

### `get_configmap`

```python
get_configmap(name: str, namespace: str = 'default') -> dict[str, Any]
```

Retrieves the full contents of a single ConfigMap.

WARNING: ConfigMaps can contain secret-shaped values (e.g. credentials stored
as plain config). When this tool is served through the k8stools MCP server, the
output passes through a redaction step by default (see the `redaction` module
and the server's `--no-redact` flag). Callers using this function directly get
the raw values and are responsible for their own redaction.

#### Parameters

- **`name`** (`str`): Name of the ConfigMap.
- **`namespace`** (`str, optional`): Namespace of the ConfigMap (default is "default").

#### Returns

dict[str, Any]
A dictionary describing the ConfigMap with the following keys:

- **`name`** (`str`): Name of the ConfigMap.
- **`namespace`** (`str`): Namespace of the ConfigMap.
- **`data`** (`dict[str, str]`): The string key/value data map (empty dict if none).
- **`binary_data_keys`** (`list[str]`): Names of any binary keys. The binary values themselves are not returned.

### `get_statefulset_summaries`

```python
get_statefulset_summaries(namespace: Optional[str] = None) -> list[StatefulSetSummary]
```

Retrieves a list of StatefulSetSummary objects for StatefulSets in a given
namespace or all namespaces, similar to `kubectl get statefulsets`.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list StatefulSets from. If None, lists from all namespaces.

#### Returns

list of StatefulSetSummary
A list of StatefulSetSummary objects, each with the following fields:

- **`name`** (`str`): Name of the StatefulSet.
- **`namespace`** (`str`): Namespace in which the StatefulSet runs.
- **`total_replicas`** (`int`): Desired number of replicas.
- **`ready_replicas`** (`int`): Number of replicas currently ready.
- **`current_replicas`** (`int`): Number of replicas created by the current revision.
- **`update_strategy`** (`str`): Update strategy type (e.g. "RollingUpdate", "OnDelete").
- **`service_name`** (`Optional[str]`): Name of the governing (headless) service.
- **`age`** (`datetime.timedelta`): Age of the StatefulSet (current time minus creation timestamp).

### `get_daemonset_summaries`

```python
get_daemonset_summaries(namespace: Optional[str] = None) -> list[DaemonSetSummary]
```

Retrieves a list of DaemonSetSummary objects for DaemonSets in a given
namespace or all namespaces, similar to `kubectl get daemonsets -o wide`.

A DaemonSet runs one pod on each node it targets; its pods are named
"<daemonset>-<5 characters>" and have `owner` "DaemonSet/<daemonset>" in
`get_pod_summaries`. A shortfall between the counts below ("desired 5,
ready 4") is often the first sign of a problem with a particular node.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list DaemonSets from. If None, lists from all namespaces.

#### Returns

list of DaemonSetSummary
A list of DaemonSetSummary objects, each with the following fields:

- **`name`** (`str`): Name of the DaemonSet.
- **`namespace`** (`str`): Namespace in which the DaemonSet runs.
- **`desired_number_scheduled`** (`int`): Number of nodes that should be running the DaemonSet's pod - the actual number of nodes it targets.
- **`current_number_scheduled`** (`int`): Number of nodes running at least one of its pods that should.
- **`number_ready`** (`int`): Number of nodes whose pod is ready.
- **`updated_number_scheduled`** (`int`): Number of nodes running a pod from the current pod template. Less than desired means a rollout is in progress or stuck.
- **`number_available`** (`int`): Number of nodes whose pod has been ready for at least minReadySeconds.
- **`number_misscheduled`** (`int`): Number of nodes running its pod that should not be.
- **`node_selector`** (`dict[str, str]`): The pod template's nodeSelector (kubectl's NODE SELECTOR column). Many DaemonSets choose their nodes with node affinity and tolerations instead, which this does not show, so an empty selector does not mean "every node"; desired_number_scheduled is the count.
- **`update_strategy`** (`str`): Update strategy type ("RollingUpdate" or "OnDelete").
- **`images`** (`list[str]`): Container images of the current pod template, in container order. A pod running a different image is from an earlier revision.
- **`age`** (`datetime.timedelta`): Age of the DaemonSet (current time minus creation timestamp).
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_hpa_summaries`

```python
get_hpa_summaries(namespace: Optional[str] = None) -> list[HpaSummary]
```

HorizontalPodAutoscalers, from `autoscaling/v2` (the v1 API has no per-metric
status): like `kubectl get hpa` and the condition and metric detail of `kubectl
describe hpa`. Answers "why did this scale, or not?", which workload history
can't: replica counts and autoscaling aren't part of a pod template.

When it scaled is in its events: `get_events(involved_kind="HorizontalPodAutoscaler")`
returns its `SuccessfulRescale` events, with counts.

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

list of HpaSummary, each with:

- **`name`**, **`namespace`** (`str`)
- **`scale_target`** (`str`): what it scales, as "Kind/name" (e.g. "Deployment/cart"), the same form as `PodSummary.owner`, so it joins with `get_workload_history`.
- **`min_replicas`** (`Optional[int]`): None means the API default, 1.
- **`max_replicas`**, **`current_replicas`**, **`desired_replicas`** (`int`)
- **`metrics`** (`list[HpaMetric]`): one per metric it scales on:
  - **`type`**: Resource, ContainerResource, Pods, Object or External.
  - **`name`**: e.g. "cpu", "memory (container app)", "requests_per_second on Ingress/main".
  - **`target`**: "80%" (average utilization, as a percentage of the pods' requests), "500m (average)" (average value per pod) or "10k" (total value).
  - **`current`**: the current reading in the target's own terms; None when the HPA has none (e.g. metrics unavailable, see ScalingActive).
- **`conditions`** (`list[HpaCondition]`): `type`, `status`, `reason`, `message`, and `since` (time since its status last changed). `AbleToScale`, `ScalingActive` (False: it can't compute a scale, often missing metrics) and `ScalingLimited` (True: the desired count was capped at min or max; the reason says which).
- **`last_scale`** (`Optional[timedelta]`): time since it last changed the replica count.
- **`age`** (`timedelta`)
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

### `get_container_metrics`

```python
get_container_metrics(namespace: Optional[str] = None) -> list[ContainerUsage]
```

Each running container's current CPU and memory use, from metrics-server
(`metrics.k8s.io/v1beta1`, like `kubectl top pod --containers`), beside its
requests and limits. Answers "how close is this container to its limit?". It's
per container, not per pod, because limits apply per container: a pod total
hides the container that's near its limit.

**What a reading is, and isn't.** metrics-server reports a recent average over a
short window (`window`, typically 15s to 1m), sampled every scrape interval.
Several things follow:

- **A spike can be missed.** A spike that ends in an OOM kill usually never
  appears in a sample.
- **A fresh instance reads low.** A container that just restarted reports its
  new instance's low usage, so "140Mi of 300Mi" right after an OOM kill doesn't
  mean memory wasn't the problem.
- **Memory is the working set:** memory in use plus recently used file cache,
  which the kernel reclaims before an OOM kill. Near the limit is common.

Each reading's `notes` say which of these apply to it.

**Without metrics-server**, the tool raises `K8sMetricsUnavailable` (a
`K8sApiError`), a normal setup rather than a fault. A permission error on the
metrics API is an ordinary `K8sApiError`.

**Replayed from a capture**, readings keep their values while `sampled`
grows, so a capture replayed a day later honestly reports "sampled 1d ago". A
capture made where metrics-server wasn't available raises the same
`K8sMetricsUnavailable` as live. One made before 3.0.0 raises it with
"predates resource metrics".

#### Parameters

- **`namespace`** (`Optional[str]`): one namespace, or all if omitted.

#### Returns

list of ContainerUsage, one per container of each running or pending pod
(finished pods have nothing to measure), each with:

- **`pod`**, **`namespace`**, **`container`**
- **`cpu_millicores`**, **`memory_bytes`** (`Optional[int]`): whole numbers for calculating; None when there's no reading (not running, or started within about one scrape interval).
- **`cpu`**, **`memory`** (`Optional[str]`): `kubectl top`-style display, e.g. "150m", "140Mi".
- **`cpu_request_millicores`**, **`cpu_limit_millicores`**, **`memory_request_bytes`**, **`memory_limit_bytes`** (`Optional[int]`): the container's requests and limits in the same units.
- **`memory_percent_of_limit`**, **`cpu_percent_of_request`**, **`cpu_percent_of_limit`** (`Optional[float]`): one decimal. CPU against its request is what an HPA's utilization target measures.
- **`sampled`** (`Optional[timedelta]`): time since the sample was taken.
- **`window`** (`Optional[timedelta]`): the span the sample averages; a fixed span, which doesn't grow on replay.
- **`started`** (`Optional[timedelta]`): time since the current instance started. Compare it with `sampled` to see which instance a reading is from.
- **`restarts`** (`int`), **`last_termination_reason`** (`Optional[str]`), **`last_terminated`** (`Optional[timedelta]`): how the last instance ended, and when.
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

### `get_node_metrics`

```python
get_node_metrics() -> list[NodeUsage]
```

Each node's current CPU and memory use, from metrics-server (like `kubectl top
node`), against its allocatable. The same sampling caveats and
`K8sMetricsUnavailable` behavior as `get_container_metrics` apply.

#### Returns

list of NodeUsage, each with:

- **`node`**
- **`cpu_millicores`**, **`memory_bytes`** (`int`), and display strings **`cpu`**, **`memory`**.
- **`cpu_allocatable_millicores`**, **`memory_allocatable_bytes`** (`Optional[int]`), and **`cpu_percent`**, **`memory_percent`** of them.
- **`sampled`**, **`window`**: as for containers.

### `get_cronjob_summaries`

```python
get_cronjob_summaries(namespace: Optional[str] = None) -> list[CronJobSummary]
```

Retrieves a list of CronJobSummary objects for CronJobs in a given namespace
or all namespaces, similar to `kubectl get cronjobs`.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list CronJobs from. If None, lists from all namespaces.

#### Returns

list of CronJobSummary
A list of CronJobSummary objects, each with the following fields:

- **`name`** (`str`): Name of the CronJob.
- **`namespace`** (`str`): Namespace of the CronJob.
- **`schedule`** (`str`): Cron schedule expression.
- **`suspend`** (`bool`): Whether the CronJob is suspended.
- **`active`** (`int`): Number of currently active (running) jobs.
- **`last_schedule_time`** (`Optional[datetime.timedelta]`): Time since the CronJob was last scheduled (None if never).
- **`last_successful_time`** (`Optional[datetime.timedelta]`): Time since the CronJob last completed successfully (None if never).
- **`age`** (`datetime.timedelta`): Age of the CronJob (current time minus creation timestamp).
- **`containers`** (`list[ContainerTemplateSummary]`): The job pod template's containers, each with name, image, and literal environment values.

### `get_job_summaries`

```python
get_job_summaries(namespace: Optional[str] = None) -> list[JobSummary]
```

Retrieves a list of JobSummary objects for Jobs in a given namespace or all
namespaces, similar to `kubectl get jobs`.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list Jobs from. If None, lists from all namespaces.

#### Returns

list of JobSummary
A list of JobSummary objects, each with the following fields:

- **`name`** (`str`): Name of the Job.
- **`namespace`** (`str`): Namespace of the Job.
- **`owner`** (`Optional[str]`): Name of the owning CronJob, if this Job was created by one.
- **`active`** (`int`): Number of actively running pods.
- **`succeeded`** (`int`): Number of pods that completed successfully.
- **`failed`** (`int`): Number of pods that terminated in failure.
- **`start_time`** (`Optional[datetime.timedelta]`): Time since the Job started (None if not started).
- **`completion_time`** (`Optional[datetime.timedelta]`): Time since the Job completed (None if not complete).
- **`conditions`** (`list[str]`): Status condition types currently True (e.g. ["Complete"], ["Failed"]).
- **`age`** (`datetime.timedelta`): Age of the Job (current time minus creation timestamp).
- **`containers`** (`list[ContainerTemplateSummary]`): The Job pod template's containers, each with name, image, and literal environment values.

### `get_custom_resource_definitions`

```python
get_custom_resource_definitions() -> list[CrdSummary]
```

The custom kinds the cluster serves: the discovery step before
`get_custom_resource_status`.

#### Returns

list of CrdSummary, sorted by name, each with **`name`** ("certificates.cert-manager.io"),
**`group`**, **`kind`**, **`plural`**, **`scope`** ("Namespaced" or "Cluster"),
**`versions`** (served ones), **`storage_version`**, **`short_names`** and **`age`**.

### `get_custom_resource_status`

```python
get_custom_resource_status(group: str, plural: str, version: Optional[str] = None, namespace: Optional[str] = None) -> list[CustomResourceStatus]
```

Custom resources' health, the part of an operator's objects that matters for
root-cause analysis: their `status.conditions` (Ready, Synced, ...) and whether
the controller has caught up with the spec. Deliberately not the objects
themselves. Raw custom resources can be thousands of lines each (Argo, Crossplane,
Flux), some operators keep credentials in spec, and reading them generally needs
wildcard permissions.

#### Parameters

- **`group`**, **`plural`**: from `get_custom_resource_definitions`, e.g. "cert-manager.io", "certificates".
- **`version`**: defaults to the CRD's stored version.
- **`namespace`**: one namespace, or all if omitted.

#### Returns

list of CustomResourceStatus, each with:

- **`kind`**, **`name`**, **`namespace`** (None for a cluster-scoped resource), **`age`**
- **`generation`**, **`observed_generation`** (`Optional[int]`): `status.observedGeneration`, or the highest a condition reports, as many operators record it per condition. Below `generation`, the controller hasn't acted on the latest spec change yet.
- **`conditions`** (`list[ResourceCondition]`): `type`, `status`, `reason`, `message`, and `since` (time since its status last changed).
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

A type the server can't read raises `K8sApiError`, as does one that doesn't exist.
Captures store each type's instances (up to 500) or, when a type wasn't readable
with the capture's permissions, the reason, which replay raises as a live call
would.

### `get_logs_for_job`

```python
get_logs_for_job(job_name: str, namespace: str = 'default', container_name: Optional[str] = None, tail: Optional[int] = None, since_seconds: Optional[int] = None, previous: bool = False) -> Optional[str]
```

Retrieves logs from the most-recently-created pod of a Job.

Job pods are short-lived, so this convenience finds the newest pod belonging to
the Job (via its `job-name` label) and returns its logs, saving the caller from
listing pods and sorting by creation time.

#### Parameters

- **`job_name`** (`str`): Name of the Job.
- **`namespace`** (`str, optional`): Namespace of the Job (default is "default").
- **`container_name`** (`str, optional`): Container within the pod. If None, defaults to the first container.
- **`tail`** (`int, optional`): Number of lines from the end of the log (default: last 1000).
- **`since_seconds`** (`int, optional`): If set, only return logs newer than this many seconds.
- **`previous`** (`bool, default False`): If True, return logs from the previous terminated container instance. See `get_logs_for_pod_and_container` for the cases - CrashLoopBackOff, a restart racing the call, a reclaimed log file - where that legitimately returns the same text as `previous=False`, or a 200 whose body is an error message.

#### Returns

str, optional
Log content, or None if the Job has no pods.

### `get_logs_for_cronjob`

```python
get_logs_for_cronjob(cronjob_name: str, namespace: str = 'default', container_name: Optional[str] = None, tail: Optional[int] = None, since_seconds: Optional[int] = None, previous: bool = False) -> Optional[str]
```

Retrieves logs from the most-recent run of a CronJob.

Finds the newest Job owned by the CronJob, then returns the logs of that Job's
most-recently-created pod. Removes the need to manually locate the right
short-lived pod for a CronJob's last tick.

#### Parameters

- **`cronjob_name`** (`str`): Name of the CronJob.
- **`namespace`** (`str, optional`): Namespace of the CronJob (default is "default").
- **`container_name`** (`str, optional`): Container within the pod. If None, defaults to the first container.
- **`tail`** (`int, optional`): Number of lines from the end of the log (default: last 1000).
- **`since_seconds`** (`int, optional`): If set, only return logs newer than this many seconds.
- **`previous`** (`bool, default False`): If True, return logs from the previous terminated container instance. See `get_logs_for_pod_and_container` for the cases - CrashLoopBackOff, a restart racing the call, a reclaimed log file - where that legitimately returns the same text as `previous=False`, or a 200 whose body is an error message.

#### Returns

str, optional
Log content, or None if the CronJob has no jobs/pods yet.

### `get_pvc_summaries`

```python
get_pvc_summaries(namespace: Optional[str] = None) -> list[PVCSummary]
```

Retrieves a list of PVCSummary objects for PersistentVolumeClaims in a given
namespace or all namespaces, similar to `kubectl get pvc`.

For each PVC, this also resolves which pods currently mount it (by scanning pod
volumes in the same scope), which is useful for spotting orphaned PVCs — claims
with an empty `mounted_by` and no owning pod. A claim that is not Bound also
carries its recent events, which say why it waits: they and the pods that
mount it are in one result.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): The specific namespace to list PVCs from. If None, lists from all namespaces.

#### Returns

list of PVCSummary
A list of PVCSummary objects, each with the following fields:

- **`name`** (`str`): Name of the PVC.
- **`namespace`** (`str`): Namespace of the PVC.
- **`status`** (`str`): Phase of the PVC ("Bound", "Pending", or "Lost").
- **`volume_name`** (`Optional[str]`): Name of the bound PersistentVolume (None if unbound).
- **`capacity`** (`Optional[str]`): Storage capacity (e.g. "10Gi"); falls back to the requested size when the claim is not yet bound.
- **`access_modes`** (`list[str]`): Access modes (e.g. ["ReadWriteOnce"]).
- **`storage_class`** (`Optional[str]`): StorageClass backing the claim.
- **`mounted_by`** (`list[str]`): Names of pods (in the same scope) currently mounting this PVC. Empty for orphaned/unmounted claims.
- **`age`** (`datetime.timedelta`): Age of the PVC (current time minus creation timestamp).
- **`events`** (`list[EventSummary]`): For a claim that is not Bound, its events, newest first, at most five (e.g. `ProvisioningFailed: storageclass.storage.k8s.io "fast-ssd" not found`, or `WaitForFirstConsumer`). Empty for a bound claim. In a replay, they come from the capture's event records.

### `get_events`

```python
get_events(namespace: Optional[str] = None, reason: Optional[str] = None, involved_kind: Optional[str] = None, involved_name: Optional[str] = None, event_type: Optional[str] = None) -> list[EventSummary]
```

Lists cluster- or namespace-wide events with optional server-side filtering.

Unlike `get_pod_events` (which is scoped to a single named pod), this supports
the sweep queries common in capacity/storage runbooks — e.g. all "Evicted"
events, or all "FailedScheduling" events — where the affected pods often have no
stable name to look up. Kubernetes expires an event record a while after its last
update (the API server's `--event-ttl`, which this API doesn't report and which
varies between clusters), so events that stopped repeating some time ago are gone.

#### Parameters

- **`namespace`** (`Optional[str], default=None`): Namespace to list events from. If None, lists across all namespaces.
- **`reason`** (`Optional[str], default=None`): If set, only return events with this reason (e.g. "Evicted", "FailedScheduling", "BackOff").
- **`involved_kind`** (`Optional[str], default=None`): If set, only return events whose involved object is of this kind (e.g. "Pod", "Node", "PersistentVolumeClaim").
- **`involved_name`** (`Optional[str], default=None`): If set, only return events whose involved object has this name.
- **`event_type`** (`Optional[str], default=None`): If set, only return events of this type ("Normal" or "Warning").

#### Returns

list of EventSummary
Matching events. Each EventSummary has the following fields:

- **`last_seen`** (`Optional[datetime.timedelta]`): Time since the event was last seen (if available).
- **`first_seen`** (`Optional[datetime.timedelta]`): Time since the first occurrence combined into this record (if available).
- **`count`** (`Optional[int]`): How many occurrences Kubernetes combined into this record: repeats of the same event on the same object are counted in one record rather than listed separately. The count covers first_seen to last_seen, not the object's lifetime - a record that stops repeating expires (after the API server's `--event-ttl`: 1h by default, but clusters vary and the API doesn't report it), and a later repeat starts a new one. For a crash-looping container, count the "Created" or "Started" events to get restarts. "BackOff" is emitted repeatedly while the kubelet waits to restart, so its count is several times the number of restarts. count divided by (first_seen - last_seen) is the average rate over that window, not the current back-off.

  A record can lag behind what it counts. By default the kubelet writes at most one event update per object and event type ("Normal" or "Warning") every 5 minutes, once a burst of 25 is used up; occurrences in between are counted but only written with the next update, which then jumps by several at once. So count and last_seen describe the most recent *written* occurrence and can trail reality by several occurrences and tens of minutes. They lag together, so the rate above still holds, but last_seen is not the time of the last restart: for that, use the container status (last_state.finished_at, state.started_at from get_pod_container_statuses) or PodSummary.last_restart, which come from the kubelet's status rather than from events. "Pulled", "Created" and "Started" share one write budget, so their counts for the same restarts can differ by a few; don't compare counts across reasons.
- **`type`** (`str`): Type of the event ("Normal" or "Warning").
- **`reason`** (`str`): Reason for the event.
- **`object`** (`str`): The involved object as "Kind/name" (or just the name when the kind is unavailable).
- **`message`** (`str`): Message describing the event.
- **`notes`** (`list[str]`): Warnings that apply to this item; empty when none do. See [Notes in results](#notes-in-results).

### `get_recent_changes`

```python
get_recent_changes(namespace: str, within: str = "30m") -> RecentChanges
```

What changed in a namespace, and when: the writes within the window to every
object in the namespace and to every cluster-scoped object (a new Namespace, a
ClusterRole), by clients other than Kubernetes' own controllers. A NetworkPolicy,
ResourceQuota or ConfigMap edit made minutes before an alert shows here, which
no other tool shows as a change.

Kubernetes keeps no history of an object. What it keeps is each object's
`managedFields`: one entry per client (manager), operation and subresource,
with the time of that client's latest such write. So:

- **Only the latest write** of each client is there, not what it changed, and not its earlier writes. A ConfigMap edited three times by `kubectl-edit` shows once, at the last edit.
- **A deletion leaves no trace.**
- **Created or updated.** A write to the object itself (no subresource) within 1s of its creation is its creation; an operator's status write half a second later is an update. An object created in the window whose creating client has written it again since gets a "created" record without a client, beside that client's "updated" one. An owned object (a pod, a ReplicaSet) was created by its owner's controller, and so was one whose recorded writes are all controllers' (Endpoints the endpoints controller has rewritten since): neither gets one.
- **Revision.** For a Deployment, StatefulSet or DaemonSet, a write to the object itself (no subresource) followed within 5s by a new revision gives that revision. That is the timing, not a recorded cause; a write to `scale` makes no revision.

How it reads them: API discovery, then a metadata-only list
(`PartialObjectMetadataList`) of every resource type that can be listed, in the
namespace and cluster-wide, so no object's spec or data reaches k8stools.
Metadata does include annotations, and a Secret made with client-side `kubectl
apply` carries its whole manifest, values included, in
`kubectl.kubernetes.io/last-applied-configuration`: so each item is cut to the
fields used (name, namespace, creation, owners, the managedFields entries
without their field lists, and a ReplicaSet's revision) as soon as it is read,
and nothing else is kept, stored or returned. Secrets are listed only if the
role may list them, which the README's read-only role doesn't grant (see its
Permissions section; the result then names Secrets as not readable). Events
and Leases are skipped: they are written continually. A type that can't be
listed (a 403, an aggregated API that is down) is named in `not_readable`, and
the rest are still read.

Kubernetes' own controllers are a list (`changes.CONTROLLER_MANAGERS`):
kube-controller-manager, kube-scheduler, kubelet, kube-apiserver and its own
controllers (`api-priority-and-fairness-config-*`, the service-CIDR
controllers), kube-proxy, clusterrole-aggregation-controller, any
`*cloud-controller-manager`, the CSI sidecars (`csi-*`, `external-*`),
snapshot-controller and minikube's storage-provisioner. Their writes are
counted in `left_out`, so nothing is hidden without saying so. Operators and
tools (helm, kops, Argo CD, cilium-operator) are clients, and listed.

**In replay** the window and ages are on the replay clock, as every other age
is (frozen: as at the capture). A capture stores every object's write records
(4.7.0 and later); one without them falls back to the objects created in the
window, from their ages, without who created them, and says that updates
aren't recorded. Kinds a capture's write records don't cover are named in
`not_recorded` (an ITBench pull lists only the kinds it pulled).

#### Parameters

- **`namespace`** (`str`): the namespace. Cluster-scoped objects are always included. A namespace that isn't among the Namespaces read (live, or the capture's) raises `K8sApiError` naming the ones that are, rather than answering "no changes": listing in a misspelt namespace finds nothing. A role that can't list Namespaces gets no check.
- **`within`** (`str, default="30m"`): the window, as "90s", "30m", "2h", "1d" or a combination ("1h30m").

#### Returns

RecentChanges, with:

- **`namespace`**, **`within`**
- **`source`** (`str`): "write records", or "creation times" for a replayed capture without them.
- **`changes`** (`list[ChangeRecord]`): newest first, at most 50; `[]` means none. Each with:
  - **`kind`**, **`name`**, **`namespace`** (left out for a cluster-scoped object)
  - **`change`** (`str`): "created" or "updated".
  - **`time`** (`datetime`), **`age`** (`timedelta`)
  - **`manager`** (`Optional[str]`): the client, e.g. "helm", "kubectl-edit", "OpenAPI-Generator" (the Kubernetes client library's default name). Left out when not recorded.
  - **`operation`** (`Optional[str]`): "Update" or "Apply" (server-side apply).
  - **`subresource`** (`Optional[str]`): "status", "scale", ...; left out for a write to the object itself.
  - **`revision`** (`Optional[int]`): see above.
- **`changes_more`** (`Optional[int]`): writes past the first 50.
- **`bulk`** (`list[str]`): a client writing more than 10 objects of one kind (and subresource) in the window gets one line instead of a record each (objects, not records: one client's Update and Apply on one object count once; the line gives the object count), e.g. "helm created 21 Deployment, newest 40m0s ago" for an install.
- **`left_out`** (`list[str]`): Kubernetes' own controllers' writes in the window, counted per client, e.g. "kube-controller-manager: 121 writes".
- **`not_readable`** (`list[str]`): resource types that couldn't be listed. Those refused with a 403 are one line, Kubernetes' own types first, then custom resource types, at most 40 named, with the count: "403 Forbidden (list): secrets, serviceaccounts, roles.rbac.authorization.k8s.io, ... (31 types)". A narrow role refuses dozens, on every call. Any other failure is a line of its own with its reason, e.g. "*.metrics.example.com: 503 Service Unavailable: ...". No line names the account.
- **`not_recorded`** (`list[str]`): replay only: common kinds the capture's write records don't cover, so writes to them are unknown.
- **`notes`** (`list[str]`): see [Notes in results](#notes-in-results).

Empty fields are left out of the result.

