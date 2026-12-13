# k8stools

Kubernetes monitoring tools for AI agents, exposed as direct Python functions or via an MCP server.

## Project layout

```
src/k8stools/
  k8s_tools.py   - Core tools: Kubernetes API wrappers with Pydantic return types
  composites.py  - Logic of the composite tools (get_namespace_health, get_workload_report)
  changes.py     - get_recent_changes: write records from managedFields (discovery, metadata-only lists)
  mock_state.py  - MockState: loads a capture file and serves it to the tool queries
  capture.py     - `k8s-capture-state` CLI: snapshots a live cluster to a capture file
  itbench.py     - `--from-itbench`: serves one pull of an ITBench-Lite snapshot to capture_state
  mock_tools.py  - Mock versions of all tools; thin delegates to MockState
  redaction.py   - Secret-redaction pass applied at the MCP server output boundary
  mcp_server.py  - MCP server (stdio or streamable-http transport)
  mcp_client.py  - MCP client used for manual testing
  fixtures/
    otel-demo.json - Built-in capture served by `--mock` (hand-maintained, modeled on Minikube + OTel Demo)
tests/
  fixtures/itbench-33-excerpt/ - Trimmed ITBench-Lite Scenario-33 (two pulls); made by fixtures/make_itbench_excerpt.py
  test_k8s_tools.py          - Unit tests for the original tools (mocked K8s API)
  test_new_tools.py          - Unit tests for the 1.1.0 tools (ConfigMaps, CronJobs/Jobs, PVCs, StatefulSets, events, log enhancements)
  test_replicaset_tool.py    - Unit tests for get_replicaset_summaries (1.2.0), incl. mock-data consistency
  test_redaction.py          - Unit tests for the secret-redaction pass
  test_mock_state.py         - Unit tests for MockState (filters, replicaset ordering, logs, replay clock)
  test_capture.py            - Capture serialization round-trip and capture-time redaction
  test_k8s_tools_realk8s.py  - Integration tests (real cluster, auto-skipped if unreachable)
  test_live_writes.py        - Integration tests that create the failure they check, in their own namespace (opt-in: K8STOOLS_LIVE_WRITE=1)
  test_mock_tools.py         - Tests for mock_tools module (incl. parity with k8s_tools.TOOLS)
  test_events.py             - Event aggregation (count/first_seen), incl. the events.k8s.io fallback
  test_cluster_binding.py    - Cluster selection: configure(), the shared binding, get_cluster_info, server flags
  test_node_conditions.py    - NodeSummary.conditions_since (condition transition times), incl. capture replay
  test_workloads.py          - get_daemonset_summaries and PodSummary.owner, incl. capture replay
  test_builtin_fixture.py    - The built-in fixture describes a cluster that could exist (owners, images, ages, log windows, histories)
  test_workload_history.py   - get_workload_history: template diffs, revisions, config refs, no env values or Secret reads, replay
  test_toolsets.py           - Toolsets: named subsets, include/exclude, server flags
  test_notes.py              - Description budgets, notes on results and logs, notes in replay
  test_composites.py         - get_namespace_health / get_workload_report: semantics, grouping, bounds
  test_init_containers.py    - Init containers and native sidecars: the pod model, composites, capture, older captures
  test_stuck_rollouts.py     - Unscheduled pods and failing Deployment conditions make a workload unhealthy (#27)
  test_itbench.py            - ITBench import: pulls, not-recorded kinds, events at the pull, log attribution, Scenario-33 regression
  test_hooks.py              - pinned_clock and use_api_client: one clock, every reader through the supplied client, restored (#30)
  test_not_recorded.py       - What a capture didn't record replays as not recorded: missing kinds, unrecorded logs, composites (#30)
  test_placement.py          - Composites' placement: nodeSelector/required affinity/tolerations against the nodes (#29)
  test_hpa.py                - get_hpa_summaries: metrics, conditions, at-max note, replay, composites
  test_endpoints.py          - get_endpoint_summaries and ServiceSummary endpoint counts
  test_metrics.py            - get_container_metrics / get_node_metrics: units, notes, the three replay cases
  test_ingress.py            - get_ingress_summaries: backend resolution, readiness, TLS by name
  test_spec_resources.py     - Requests/limits from the pod spec when the status has none (pre-1.33, ITBench), live and replay (#32)
  test_networkpolicy.py      - get_networkpolicy_summaries: stated effects by the API's rules, selected pods, composites, replay (#31)
  test_forbidden.py          - A 403 is K8sForbidden; capture records an unreadable kind and carries on; replay and composites say so (#33)
  test_log_search.py         - get_log_pattern_summary, grep before tail, where a log starts: live, capture and replay (#34); the capture's byte cap (#36)
  test_report_logs.py        - The workload report reads every pod's log; a cut line keeps its match; lines_from/log_starts (#35)
  test_custom_resources.py   - CRDs and custom-resource conditions; per-type permissions in capture
  test_recent_changes.py     - get_recent_changes: reader, window, controllers, revisions, replay, fallback, capture, ITBench (#38)
  test_quotas.py             - get_quota_summaries, the namespace view's quota lines, capture and replay (#38)
  test_routing_and_rollout.py - Service routing fields (#40) and Deployment rollout strategy (#41): summaries, report lines, replay
  test_webhooks.py           - get_webhook_configurations (#39): rules, selectors, backends, unserved resources, one namespace, replay, the report's lines, ITBench
  test_pod_phase.py          - PodSummary phase/reason/message, replay of older captures, Succeeded and Failed pods in the composites (#48)
  test_log_decoding.py       - Log decoding at the API boundary (bytes vs str), `previous` plumbing, log redaction
  test_mcp_client.py         - MCP client tests
  test_mcp_errors.py         - Anticipated failures reach MCP clients with their reason; crashes stay generic; one-line API errors
  test_version.py            - Asserts pyproject and package __version__ agree
```

## Changelog

`CHANGELOG.md` records user-visible changes per release, newest first. Add to the
top entry (`## X.Y.Z — unreleased` until tagged) in the same change that makes
them, and call out behavior changes under **Changed**. It links from the README
and from the package metadata (`[project] urls`), so it shows on PyPI.
`docs/ROADMAP.md` holds only planned and deferred work.

**Tie changes to issues.** Each release that closes GitHub issues lists them
first, under **Issues fixed** (linked, with the issue's title). Commit messages
name the issue they resolve with `fixes #N` (or `refs #N` for partial work), so
GitHub links the commit and closes the issue when it reaches `main`.

## Environment setup

```bash
cp envrc.template .envrc
# Set KUBECONFIG in .envrc to point to your kubeconfig file
direnv allow   # or source .envrc manually
uv sync
```

The `.envrc` sets `KUBECONFIG` and adds `.venv/bin` to `PATH`. The MCP server's `mcp.json` config also reads from `.envrc` via `envFile`.

## Running tests

```bash
# Unit tests only (no cluster needed)
uv run pytest tests/test_k8s_tools.py tests/test_mock_tools.py -v

# Integration tests against a real cluster (skipped automatically if unreachable)
KUBECONFIG=~/.kube/your-config.yaml uv run pytest tests/test_k8s_tools_realk8s.py -v

# Integration tests that create objects (an unbound claim, a stuck rollout) in a
# k8stools-test-* namespace and delete it afterwards; skipped unless asked
K8STOOLS_LIVE_WRITE=1 uv run pytest tests/test_live_writes.py -v

# All tests
uv run pytest -v
```

## Tool design patterns

Tools in `k8s_tools.py` follow three patterns:

1. **kubectl-like** — Pydantic models mimicking `kubectl` output (e.g. `get_pod_summaries` ≈ `kubectl get pods -o wide`)
2. **API-typed** — Pydantic models that match K8s client types with lesser-used fields omitted (e.g. `get_pod_container_statuses`)
3. **Raw dict** — `to_dict()` on the K8s client object; return type is `dict[str, Any]` with fields documented in the docstring (e.g. `get_pod_spec`)

Use the `Duration` type (`k8s_tools.Duration`) for age/duration fields, not a bare
`datetime.timedelta`. It is a `timedelta` that normalizes to whole, non-negative
seconds on validation. Pydantic describes a `timedelta` as
`{"type": "string", "format": "duration"}` but serializes a microsecond-bearing one
as `"P2DT5M27.978616S"`; JSON Schema's `duration` format points at RFC 3339
Appendix A, whose grammar allows neither a decimal point nor a sign. An MCP client
that validates structured output against the declared schema (ajv does; Python's
`jsonschema` skips `duration` unless the optional `isoduration` extra is installed)
therefore rejected the whole call, on every row of every list tool. Since every age
is `now() - <k8s timestamp>` and Kubernetes timestamps are whole-second, the
fractional part was never information — just the microseconds of that one `now()`.
This is the same rule `MockState`'s replay clock already applies, for the same
reason. `tests/test_duration_format.py` checks each model's serialized output
against the format its own schema declares.

`Duration` means an *age* (time from some moment until now). For a fixed span
between two moments — `ContainerStateTerminated.ran_for` — use `k8s_tools.Interval`,
which has the same normalization and schema. The difference is capture replay:
`MockState` advances every age by the time since the server started, so a span
declared as `Duration` grows on replay (a 60s run read back as 1d+60s a day in).

Use snake_case field names. Include `pod_name`/`namespace` in container-level models for context.

All tools are collected in the `TOOLS` list in `k8s_tools.py` for agent/MCP registration.
A new tool lands in the `all` and `investigate` toolsets automatically
(`TOOLSET_NAMES`); decide whether it belongs in `triage` too, and if it duplicates
what another tool already answers, add it to `OVERLAPPING_TOOLS` instead of
`investigate`. Every tool's description is context on every turn, so keep the
set small.

**Search the whole log, and say where it starts** (#34). `get_log_pattern_summary`
and the workload report's `grep` read the whole retained log
(`_read_whole_log`), not a tail. `limit_bytes` keeps the *first* bytes, so a tail
or a whole log past the cap would lose its newest lines; both readers ask again
for fewer lines instead (a minikube apiserver log is weeks long). A tail that
left lines out gets a note with where the log starts (`_log_start`, a 64-byte
read; `_log_extent_note`). Times are the kubelet's line prefix (`_line_time`),
never times parsed from the message: replay moves only the prefix, with
everything else. The capture stores each log's start as the kubelet wrote it
(`log_starts`), like the lines it is compared with; a capture without it says
the start is unknown, never that the log was whole. The capture reads with its
own cap (`_read_capture_log`, `CAPTURE_LOG_BYTES` = 16 MiB), not the tools' 1
MiB: `--max-log-lines` is how much history it keeps (#36: 4.6.0 kept 2,675 of
10,000 lines). It records `log_limits` and each log the byte cap cut
(`log_cut_by_bytes`), and replay's notes name the limit that cut a log.

**Every pod's log, and the match in a cut line** (#35). The workload report
reads the focus pod's logs, then the others' (`_logs`): with `grep`, every log
of up to `_MAX_GREP_PODS`, so each reports its count; without, a short tail of
up to `_OTHER_LOG_PODS`. A healthy workload's focus pod is just the first
listed, and in itbench-80 the other Kafka pod held the evidence. Lines past
the focus pod's share `_MAX_LOG_LINES`; pods not read are named. `_clip` cuts
a line past `LOG_LINE_CHARS` around its first match, keeping the timestamp.
`LogTail.log_starts` comes from `get_log_start`, which is deliberately not in
`TOOLS` (composites read only `api` functions, and the log tool returns text).

The log readers decode the response themselves and pass `_preload_content=False`.
The log endpoint is the only call whose body is a bare scalar rather than a model,
and the generated client declares its response type as `str`, then produces it with
`str(data)`. Since kubernetes 36 the body reaching that call is `bytes` (older
clients decoded it in `rest.py`), so it returned `repr(bytes)` — one `b'...'` line
with newlines as the two characters `\n`, useless as logs and silently breaking any
caller that greps. Asking for the raw response and decoding in
`_decode_log_response` bypasses that deserialization; non-2xx responses still raise
`ApiException` either way, so error handling is unchanged. Decoding is
`errors="replace"`, not strict: container logs are arbitrary bytes and `limit_bytes`
truncates at a byte offset that can split a character. Don't set
`_preload_content=True` here again — `tests/test_log_decoding.py` pins it off, and a
test fake that returns `str` hides the whole failure, which is how it shipped.

`previous=True` has three Kubernetes behaviors that read as bugs (identical output
during CrashLoopBackOff, a restart shifting the window between two calls, and a
reclaimed log file answering 200 with `unable to retrieve container logs`). All
three are in README's "Previous-instance log semantics" and `docs/TOOL_REFERENCE.md`.
The first is noted in the log itself (below); don't "fix" the first two in code.
The third is the exception (#24): the log readers raise `K8sLogReclaimed` (a
`K8sApiError`) instead of returning the kubelet's text, because agents read that
text as the process's output even with a note above it, and `LogTail` reports
`available: false` with no lines. Detection is in `_with_log_notes`, shared by
the live tools and `MockState`; `_read_pod_log` returns the body unchanged, so
captures record it and replay raises the same error.

### Composite tools (#13)

`get_namespace_health` and `get_workload_report` give in one call what an agent
otherwise assembles from five or six. Rules that keep them trustworthy:

- **Built only from the tool functions**, passed in as `api` (`k8s_tools`,
  `mock_tools`, or a `MockState` in tests), so they answer identically live and
  from any capture and need nothing in the capture format. Their models live in
  `k8s_tools.py` with the others; the logic is in `composites.py`, imported when
  a tool is called (importing it at load time made a cycle).
- **Facts and fixed Kubernetes semantics only.** Exit-code meanings, the
  exit-137-without-OOMKilled disagreement, what an event window is, that a
  template's age isn't how long it's been healthy. No ranked causes, no "this
  was an OOM". A shared failure signature is grouped, not explained.
- **Older captures must not give wrong answers.** Pods link to workloads by
  `PodSummary.owner`, which captures before 2.3.0 lack, so an owner-less pod is
  matched by its generated name, with `NOTE_MATCHED_BY_NAME`. Without that,
  every workload of k8srca's 2.2.0 captures read 0 restarts. A workload whose
  pods can't be found reports `restarts` as None (unknown), never 0.
  `test_the_mock_fixture_without_owners_gives_the_same_picture` guards this.
- **Group by what repeats.** Common failures share exit code, reason and memory
  shape; lifetimes are shown, not matched (one workload's instances lived 2s,
  7s, 20s on successive restarts).
- **Restart cadence from container status, never event counts** (event records
  lag): `instance_lifetime` is `ran_for`; `restart_gap` is finished-to-next-start,
  or the wait so far.
- **State where history stops; don't estimate past it** (#24). The API keeps one
  termination per container. Pod age (`Instance.pod_age`) and the restart count
  are facts; onset, average cadence and anything computed from event spans are
  not offered. Nor is any figure derived from a restart count and a span (#26):
  4.0's `restarts_per_day` (restarts over pod age) was read as a steady rate and
  so as a timeline ("crash-looping for 163 days"), though a count has no times. `NOTE_RESTART_HISTORY` points to metrics or logs instead.
- **Ready is not healthy** (#24): a ready workload with a restart (a container
  running again after a termination) within `_RECOVERING_WINDOW` (24h) goes in
  `recovering`, in full, most recent first, capped at 10 (`recovering_more` lines
  after). A fixed window, stated in `NOTE_RECOVERING`; no "abnormal" threshold.
- **Not scheduled is not healthy** (#27): a pod with no node has no container
  statuses, so nothing in it waits, and mid-rollout the old pods keep `ready >=
  desired`. A pod with no node makes its workload unhealthy, with the
  scheduler's reason (`PodSummary.unscheduled`), and so does a Deployment's
  `Progressing=False` or `ReplicaFailure=True` (the latter with no pod at all).
  `ready` stays the count of pods serving. Captures before 4.1.0 have no reason:
  there a pod with no node and no container status counts, with "reason not
  recorded" (not node alone: test captures leave running pods' node unset).
  The unbound claims an unscheduled pod mounts go in `claims`, with the claim's
  newest event: the scheduler's "unbound immediate PersistentVolumeClaims" says
  nothing of why. Claims are read only when some pod is unscheduled.
- **Count the nodes a pod's constraints admit** (#29): the scheduler's message
  names only each node's first failing filter, so a cited taint may be on a node
  the selector rejects too. `placement` counts, per unscheduled pod, the nodes
  its nodeSelector and required node affinity admit and how many of those have
  an untolerated NoSchedule/NoExecute taint, by the API's matching rules
  (`NOTE_PLACEMENT` says it's k8stools' evaluation). Nodes are read once, only
  when some pod is unscheduled; unreadable nodes or spec say "not evaluated",
  never drop the line.
- **Init containers apart** (#24): a completed init container (exit 0) is never
  a termination; one that hasn't completed makes the workload unhealthy and is
  named. `WorkloadReport.init_containers` is always serialized (`_keep_empty`), so
  "none" doesn't vanish into a dropped field.
- **Bounded:** healthy workloads are a one-line string each; compact models
  (`_Compact` drops empty fields; the server sends a result twice), at most 20 events and 100 log lines of 300 characters; tests
  hold the namespace view and reports to budgets on the `--mock` fixture.
- **A NetworkPolicy is what its rules allow, not what it's called** (#31):
  ITBench's `frontend-block-all-ports` is `ingress: [{}]`, allow-all. Effects
  are derived from the stored rules (`network_policy_effect`, `DERIVED_FIELDS`),
  so a fix reaches old captures; selected pods are stored, matched at capture.
  Keep `[{}]` vs `[{podSelector: {}}]` and one peer with two selectors (both)
  vs two peers (either) worded apart. A workload's policies combine as a union
  per direction. Unrecorded or unreadable policies give no line, never "no
  NetworkPolicy selects these pods"; a role without the permission must not
  fail the report.
- **A webhook is called only if its rules and selectors say so** (#39). The
  report's `admission_webhooks` lists those covering pod CREATE whose
  namespaceSelector matches the namespace's labels and whose objectSelector is
  empty or matches one of the pods (any, when there are no pods: a webhook
  refusing creates leaves none; the line says the selector wasn't matched). Selectors are stored as text, as
  `_selector_text` writes them, and matched at query time
  (`selector_text_matches`) against `NamespaceSummary.labels` and the
  capture's pod labels, so replay filters as live. Unknown namespace labels
  filter nothing, with a note; webhooks unrecorded or unreadable give no line,
  never "no admission webhook". Backend state and `unserved_resources` are
  stored as read, like `ServiceSummary.ready_endpoints`; an ITBench import
  sets `unserved_resources` to None (its discovery serves only the pull's
  kinds). A webhook's consequences go on its report line, not in detached
  notes ("its backend" can't name one of several). The report reads
  `get_namespace_webhooks` (not a tool), which skips the discovery: every
  report pays for it, and a listed webhook's pod rule is always served.
- New data sources (HPA, endpoints, metrics: #14-#16) extend `WorkloadHealth`
  and `WorkloadReport` with fields, rather than adding tools to `triage`.

### Descriptions and notes (#20)

A tool's docstring is its MCP description, sent to the model on every turn of
every agent that has the tool. Keep it to what question the tool answers, its
parameters, and at most one warning: `tests/test_notes.py` holds each to 700
characters, their average to 300, and the `triage` toolset to 2,400, measured
as the server sends them (`mcp_server.tool_description`: the docstring without
the indentation Python 3.12 keeps). The field-by-field reference lives in
`docs/TOOL_REFERENCE.md`, maintained by hand; update it with the code.

A warning that applies to particular results goes in those results:

- **Models** get a `notes: list[str]` derived in a `model_validator` from the
  item's own fields, recomputed on every construction (input is ignored). That
  makes a replayed capture, even one made before the note existed, note the same
  things as a live call. `mock_state.DERIVED_FIELDS` keeps notes out of captures.
  Note texts are module constants (`NOTE_*`), so tests and the reference cite them.
- **Logs** are plain strings, so notes are `[k8stools] note: ` lines at the top
  (`LOG_NOTE_PREFIX`), from the container's status at call time. The capture reads
  logs with `_read_pod_log`, which adds none, and `MockState` adds notes for the
  replayed state; never store a noted log.

Several of these warnings exist because agents kept misreading the data (event
counts and lag, node Ready time, previous-instance logs, `ran_for` vs restart
cadence). Moving one out of a description is fine; dropping it isn't.

`print_*` companion functions exist for each `get_*` summary/spec function — for human-readable debugging output only. The log readers (`get_logs_for_pod_and_container`, `get_logs_for_job`, `get_logs_for_cronjob`) have no `print_*` companion since they already return a printable string.

## Error handling

```python
raise K8sConfigError("Could not load kube config")                   # config/connection problems
raise _api_error("Error fetching pods", e) from e                    # API operation failures (K8sForbidden for a 403)
```

Build the error from a Kubernetes client exception with `_api_error(prefix, e)`
(its text is `_api_error_text(e)`), never `{e}`: `str(ApiException)` is ~700
characters of response headers and raw JSON around the one sentence that matters
(`404 Not Found: pods "x" not found`), and a urllib3 connection error names an
object by its address. (#25)

**These messages reach agents.** The MCP library passes an exception's text to the
client only for its `ToolError`; anything else is reported as a crash, "Error
executing tool <name>". `mcp_server.report_anticipated_errors` turns `K8sApiError`,
`K8sConfigError` and urllib3 connection errors into `ToolError` (message redacted
when redaction is on) and leaves every other exception a crash. So raise a
`K8sApiError` subclass for any failure an agent should read and act on, and write
its message for that reader. Python callers get the original exceptions.

## Cluster binding and the global API clients

Lazy singleton initialization pattern used throughout:

```python
global K8S
if K8S is None:
    K8S = _get_api_client()
```

`_get_api_client()`, `_get_apps_v1_api_client()` and `_get_batch_v1_api_client()`
all build on **one** `ApiClient`, the process's cluster binding (`_BINDING`),
resolved once by `configure(kubeconfig, context)` — called at startup by both CLIs —
or lazily on first use. Invariants:

- **One binding for every API group.** The helpers used to load the kubeconfig
  separately on each group's first use, and each API object snapshots the global
  default `Configuration` when constructed, so a `kubectl config use-context`
  between a server's first pod query and its first deployment query split it
  across two clusters. Don't reintroduce a per-helper `load_kube_config()`.
- **An explicit selection never falls back to in-cluster config.** The client
  raises the same `ConfigException` for a misspelled context as for a missing
  kubeconfig; falling back would bind a server in a pod to the pod's own cluster.
  An explicit selection that fails raises `K8sClusterSelectionError` (a
  `K8sConfigError`), which stops the MCP server; with no selection, the server
  starts anyway and each call reports the problem, as it always has.
- **The binding never touches the process-wide default `Configuration`** (it passes
  `client_configuration`), so library callers' own kubernetes clients are left alone.
- Resolution: `--kubeconfig` / argument, then `KUBECONFIG`, then `~/.kube/config`;
  `--context` / argument, then `K8STOOLS_CONTEXT`, then `current-context`. There is
  deliberately no `K8STOOLS_KUBECONFIG`: `KUBECONFIG` already is that variable.
  The kubernetes client reads `KUBECONFIG` once, at import
  (`KUBE_CONFIG_DEFAULT_LOCATION`), so setting it at runtime has no effect.

**Two hooks** let a converter run the real tools against a recorded snapshot
(#30): `use_api_client(api_client, ...)` swaps the binding (and clears the group
clients) for a block and restores both; `pinned_clock(at)` sets what `_now()`
returns. Read the time only through `_now()`, never `datetime.now()`, and build
any new client from `_binding().api_client`, or an import reads the wrong time or
reaches a real cluster. `capture_state` pins the clock to its `captured_at` for
the whole capture.

`get_cluster_info` reports the binding. Its replay counterpart answers from the
capture's optional top-level `cluster` record (context, server, server version —
never the kubeconfig path) with `source="capture"`.

## Using tools directly in an agent

```python
from k8stools.k8s_tools import TOOLS
from k8stools.redaction import wrap_with_redaction

agent = Agent(model="openai:gpt-4.1", system_prompt=SYSTEM_PROMPT,
              tools=[wrap_with_redaction(fn) for fn in TOOLS])
```

`TOOLS` returns raw values; only `k8s-mcp-server` and `k8s-capture-state` redact.
Anything that composes `TOOLS` itself must wrap them, and README examples must
show the wrapping (a downstream server copied the unwrapped example and served
unredacted output).

## MCP server

```bash
# stdio (default) — for local coding agents (e.g. Cursor)
k8s-mcp-server

# HTTP — for remote access
k8s-mcp-server --transport=streamable-http --port=8000

# Mock mode (no real cluster needed) — serves fixtures/otel-demo.json
k8s-mcp-server --mock

# Replay a capture of your own; `frozen` pins ages for a repeatable test suite
k8s-mcp-server --state-file incident-1234.json
k8s-mcp-server --state-file incident-1234.json --state-time frozen

# Pin a cluster (default: KUBECONFIG / ~/.kube/config and its current-context)
k8s-mcp-server --kubeconfig ~/.kube/prod.yaml --context prod-eu
K8STOOLS_CONTEXT=prod-eu k8s-mcp-server

# Disable secret redaction (on by default)
k8s-mcp-server --no-redact

# Serve a subset of the tools: triage | investigate (default) | all
k8s-mcp-server --toolset triage --include get_pod_spec
```

## Mock state capture & replay

`k8s-capture-state` snapshots a live cluster into a single JSON file that
`MockState` replays through the whole tool surface. Design and its deviations:
`designs/mock-state-capture.md`.

```bash
k8s-capture-state -o incident-1234.json                    # whole cluster
k8s-capture-state --namespace otel-demo -o incident.json   # one namespace
```

Invariants worth preserving when touching this code:

- **All time is stored relative to `captured_at`** (`<field>_seconds` for
  `timedelta`, `<field>_offset_seconds` for `datetime`) and reconstructed against
  the server's start time. This is what makes *intervals between* resources survive
  replay — "deployment 8d old, current replica set 7h34m old, so it was upgraded
  7h34m ago". The replay clock quantizes to whole seconds and samples once per
  query to keep that exact; don't reintroduce per-field `datetime.now()`.
  One clock for everything replay returns: datetimes are re-anchored so
  capture time becomes server start time, and that includes
  `get_cluster_info().captured_at` (the anchor itself) and the kubelet's
  timestamp prefix on each log line (`_reanchor_log`). Anything that reports a
  time from the file verbatim contradicts the rest. Tests that capture and
  replay at the same instant cannot see this; use a capture date in the past.
  Only ages advance: an `Interval` field is stored under the same `_seconds` key
  but read back unchanged. Replay tests that freeze the clock can't tell the two
  apart (frozen elapsed time is zero), so test a new duration field on an
  advancing clock with a `server_start_time` in the past.
  A `dict[str, Duration]` (`NodeSummary.conditions_since`) is stored as a map
  under `<field>_seconds` and each value advances (the codec looks through a
  dict to its value type).
- **`MockState` must match the real tool's documented behavior**, not just its
  types — filter semantics, result ordering (`get_replicaset_summaries` re-sorts
  at query time), and which failures raise vs. return empty.
- **The capture applies redaction itself.** It is a library consumer of the `get_*`
  functions, so it bypasses the MCP server's redaction boundary; without an
  explicit `redact_object` pass it would write raw secrets to disk while the server
  in front of the same cluster redacted them. `tests/test_capture.py` guards this.
- **Resource metrics are one sample, kept apart.** The capture stores the usage
  tools' results under `metrics`, with `available: false` and the reason when
  metrics-server isn't there (that doesn't fail a capture; a permission error
  does). Replay keeps the values and lets `sampled` grow; `window` is an
  `Interval`. Three cases stay distinct and all raise `K8sMetricsUnavailable`
  with different messages: recorded unavailable (as live), and no `metrics` key
  (the capture predates them). Never fill in a missing reading.
- **Not recorded is not none** (#30). A top-level list the capture lacks
  (`_RECORDED_KINDS`) makes its replay tool raise `K8sNotRecorded`, never
  return `[]`: an older capture with no `endpoints` said no Service had a
  backend. The same for a container missing from `logs`, and from
  `previous_logs` when it restarted; a recorded `''` stays empty. One rule for
  every capture, live or imported. The composites read such kinds through
  `_recorded` and name them in one note. Live tools never raise it.
- **Forbidden is not fatal, and not none** (#33). A 403 is `K8sForbidden`
  (`_api_error` builds every API error; don't raise `K8sApiError` from an
  `ApiException` directly). The capture reads each kind through `_Reader`: a
  403, or a 404 for an unserved API, goes in the top-level `unreadable` map
  (`{key: {namespace or "": reason}}`) and the capture carries on; replay's
  `_records(key, namespace)` raises `K8sNotRecorded` for that namespace or an
  all-namespace query. Pods, and namespaces without `--namespace`, stay
  required; other errors still fail. A 404 counts only on a list: a single
  object read through `_Reader.one` (a workload's history) that 404s was
  deleted mid-capture and is skipped. Stored reasons drop the 403's `User
  "..."` (`_without_user`): captures get published. A capture with an
  `unreadable` map is `CAPTURE_VERSION_WITH_GAPS` ("2"), so older readers,
  which would answer "none", refuse it; a complete one stays "1". Live,
  `_recorded` treats `K8sForbidden` like an unrecorded kind (named by the
  reader's function name, `_READER_KINDS`), in its own "Not readable with
  these credentials" note.
- **An ITBench import runs the real capture** (#30): `itbench.SnapshotRest`
  answers the API from one pull, under `use_api_client` and `pinned_clock`, and
  `import_snapshot` then removes what the snapshot didn't record and states
  what it never collected, rather than teaching `capture_state` about it. A
  pull lists nothing for a kind with no objects, so a kind missing from the
  pull is not recorded, never none. Logs are OTel SDK records: no container
  name (attribute only to a pod's sole container or one named like the
  service), a `container.id` that matches no container (don't use it), and
  only the current instance's (by start time); replay notes their source
  (`source.logs == "otel"`, `NOTE_LOGS_FROM_OTEL`). Previous-instance logs are
  never imported.
  `SnapshotRest` (and the test fakes in `test_hooks.py`) sit under the
  generated client at the REST layer, whose interface changed in kubernetes
  37: 36 calls `GET(url, query_params=...)`, 37 `request(method, url)` with
  the query in the URL and reads `read()`/`headers`/`response`. Keep both;
  CI installs the newest client, so a third shape shows up there first.
- **A pod not in the capture does not exist** for any tool. `mock_tools` no longer
  synthesizes answers for unknown pod names, and `get_pod_container_statuses`
  raises for one, as live.
- **An unbound claim's events are derived, not stored** (#28). Replay fills
  `PVCSummary.events` from the capture's event records, so captures from before
  the field replay it, and the capture drops it rather than store a copy that
  could disagree with the event list.
- **Init container statuses: absent means unknown, `[]` means none** (#24). A pod
  record's `init_container_statuses` key is written only when they were read;
  replay turns a missing key into `init_containers=None` with
  `NOTE_INIT_NOT_RECORDED`, never `[]`. Native sidecars are stored and served in
  `container_statuses` with `sidecar: true`.
- **Write records are every object's, and metadata only** (#38). The capture's
  `writes` holds each object's `managedFields` entries (manager, operation,
  subresource, time; never `fieldsV1`) for every listable type, read by
  discovery and `PartialObjectMetadataList` (`changes.METADATA_ONLY`, no
  fallback to a full list, which for Secrets would carry their values).
  Metadata includes annotations, and a Secret's
  `last-applied-configuration` holds its values (#43): `changes._kept` cuts
  each item to the fields used as it arrives; keep it first in `_list`. All
  objects, not a window: replay applies any. Unlisted types are named
  (`not_readable`, a list of `{kind, reason}`: a map keyed "secrets" got its
  reason redacted), never fatal; reasons drop `User "..."`. Kubernetes' own
  controllers are one tuple, `changes.CONTROLLER_MANAGERS`, counted in
  `left_out`, never silently dropped. A capture without `writes` falls back to
  creation ages and says updates aren't recorded; one with them names the
  `EXPECTED_KINDS` it lacks (an ITBench pull lists only what it pulled).
  A namespace not among the recorded Namespaces raises (listing in a
  misspelt one finds nothing, which read as "nothing changed").
  `SnapshotRest` answers discovery from the pull's own kinds. A revision is
  reported by timing only (created within 5s after a spec write), and the note
  says so.

The built-in fixture lives under `src/k8stools/` (not `tests/`) because
`--mock` serves it, so it has to ship in the wheel. It is **hand-maintained**, not
a raw capture (it began as the pre-2.0 mock data, re-encoded): a real capture is
megabytes, and a test cluster has no CronJobs, Jobs or PVCs to show. When a tool
gains a field, add it to the fixture by hand, with values that agree with the
rest of it. `tests/test_builtin_fixture.py` checks that it does (owners exist and
run the pod's images, nothing predates its namespace, logs fall inside the
instance that wrote them, restarts fit the pod's age at the backoff cap).

Captures are written **indented, and uncompressed by default**, on purpose: these
files get re-captured and re-committed, and git deltas successive versions of
indented JSON well while it cannot delta a gzip blob at all (measured: +61 KB per
update as `.json`, +358 KB as `.gz`). An output name ending in `.gz` writes
gzipped for files that travel outside a repo; reading detects gzip by magic bytes,
not by extension.

## Secret redaction

`redaction.py` applies a single redaction pass to every tool's return value at the
MCP server output boundary (`mcp_server.py` wraps each tool with
`wrap_with_redaction`). It is **on by default** and opt-out via `--no-redact` or
`K8STOOLS_REDACT=0`. It matches secret-shaped values (AWS keys, JWTs, PEM private
keys) and values under keys/env-var names matching
`key|secret|token|password|credential` **as a whole word** (names split on
separators and camelCase, so `apiKey` matches and `VALKEY_ADDR` does not),
replacing them with a visible `[REDACTED]` marker.

Redaction is **span-granular, with two deliberate exceptions.** A matched token
(AWS key, JWT) is replaced where it sits, leaving the surrounding text readable.
The exceptions:

- **PEM blocks go whole.** The pattern matches only the `-----BEGIN ... PRIVATE
  KEY-----` header, and the secret is the base64 body *after* it — substituting
  just the matched span would black out the header and publish the key. Hence the
  `_TOKEN_SHAPE_RES` / `_CONTAINMENT_SHAPE_RES` split: never move a pattern into
  the former unless its match is the entire secret.
- **A string that parses as a JSON object/array is recursed into** and
  re-serialized, rather than treated as one opaque value. Config-as-JSON under a
  single ConfigMap key is common, and opacity failed in both directions: one
  incidental token match blacked out an entire non-secret config file, while a real
  `{"password": ...}` inside a blob was invisible to the name rule and passed
  through verbatim. Nothing is re-serialized when nothing matched, so clean values
  keep their exact formatting.

  The `key` exemption below applies *inside* these blobs too. Lifting it there
  looked obviously right — those names are the author's, not Kubernetes schema —
  and re-measuring said otherwise: on the 38-pod cluster it added 12 redactions,
  every one `tags[].key: "instance"` in a Grafana dashboard ConfigMap, and no
  secrets. Structural `key` fields dominate inside config documents just as they do
  in the API. With the exemption kept, this whole change is redaction-neutral on
  that cluster: same 6 redactions, same paths, same values as before it.

**Context rules (#12)** catch a credential embedded in a longer string by what
surrounds it — URL userinfo, a sensitive `--flag=`/`--flag value`/`-Dprop=`,
`Password=`/`password=` connection strings, query parameters including presigned
URL signatures, `["--token", "x"]` in an argv list, and SQL's quoted `PASSWORD
'...'` / `IDENTIFIED BY '...'` (#22) — replacing only the credential. In setting
names (not field or env-var names), the plural `keys` doesn't count (#23):
`?contextKeys=telescopes` lists names; `tokens` and `credentials` still do. Two principles keep them from over-reaching, and both were driven by
measurement rather than reasoning:

- **A reference is not a secret.** Nothing is redacted that only *locates* one:
  `$(VAR)`/`${VAR}`/`$VAR` (uppercase, so `$Password123` still counts),
  templates, file paths, booleans, masks, and names ending in a location word
  (`--password-file`, `--secret-name`). This applies to the name rule as well.
- **Running text is fuzzy.** A `--flag value` pair inside one string (logs,
  `sh -c`, `--help` output) needs a credential-like value: a digit, a symbol, or
  16+ characters. Measured on benben's logs, prose and help text otherwise gave
  `--tls-sni-cert-key multiple times` and `--kubelet-client-key string`. Argv
  lists and `name=value` settings don't need it.

The measurement that set them: an unredacted benben capture went from 6
redactions (3 not secrets: two `topology_key`, one `"true"` label) to 6, all
secrets (the OTel demo database password in three formats, plus the three env
vars). Re-measure the same way when changing any rule: capture with
`--no-redact` into the scratchpad, diff old and new `redact_object` leaf by
leaf, read every hit, then delete the capture. `k8s-capture-state --redact-file`
re-applies the current rules to an existing capture; the capture also redacts pod
labels, so the whole-file pass and capture-time redaction agree.

`bytes` values are decoded, redacted, and re-encoded rather than falling through
to the scalar branch — no tool returns bytes now that the log readers decode at the
API boundary, but that branch is what let container logs nearly escape this pass.

A field named *exactly* `key` is exempt — in the Kubernetes API that is always
structural (taint, map entry, label selector, projected-volume item), never a
credential. Before that exemption a real 38-pod capture produced 139 redactions of
which 3 were secrets; after, 5. If you widen the name rule, re-measure against a
real capture rather than reasoning about it — the false positives are not where
you would guess (toleration keys, `ca.crt`, and `secretKeyRef.key`, which is a
pointer to a secret, not a secret). Direct Python callers of the tool functions get raw values (no redaction) and
can call `redaction.redact_object` themselves. We never read a Secret's values:
no reader returns Secret objects, and `get_recent_changes` lists Secrets
metadata-only (dropping annotations, which can hold values, as each arrives),
only when the role grants `list secrets`, which the README's role
leaves out on purpose (that permission reads values through any other client).

Example `mcp.json`:
```json
{
  "servers": {
    "k8stools-stdio": {
      "command": "${workspaceFolder}/.venv/bin/k8s-mcp-server",
      "envFile": "${workspaceFolder}/.envrc"
    }
  }
}
```

## Design goals

- Read-only tools first; state-modifying tools will be kept in a separate module when added
- Quality over quantity: well-documented, strongly typed, useful for real monitoring/RCA agents
- Mock data modeled on a Minikube instance running the OpenTelemetry Demo app, kept internally consistent by tests
