# Sandbox, Policy, BYOC, and Agent Session Workflows

## Contents

- [Workflow 3: Sandbox Lifecycle](#workflow-3-sandbox-lifecycle)
- [Workflow 4: Policy Iteration Loop](#workflow-4-policy-iteration-loop)
- [Workflow 5: BYOC (Bring Your Own Container)](#workflow-5-byoc-bring-your-own-container)
- [Workflow 6: Agent-Assisted Sandbox Session](#workflow-6-agent-assisted-sandbox-session)

## Workflow 3: Sandbox Lifecycle

### Create with options

```bash
openshell sandbox create \
  --name my-sandbox \
  --provider my-github \
  --provider my-claude \
  --policy ./my-policy.yaml \
  --label team=agents \
  -- claude
```

Key flags:

- `--provider`: Attach configured credential providers for API keys, tokens, and other secrets (repeatable)
- `--policy`: Custom policy YAML (otherwise uses built-in default or `OPENSHELL_SANDBOX_POLICY` env var)
- `--gpu [COUNT]`: Request the driver's default GPU selection or a specific GPU count
- `--cpu`, `--memory`: Set per-sandbox compute sizing. Docker/Podman apply limits; Kubernetes applies matching requests and limits.
- `--driver-config-json`: Pass experimental driver-specific sandbox configuration
- `--template NAME`: Create from a named sandbox workload template. Conflicts with inline workload flags such as `--from`, `--gpu`, `--cpu`, `--memory`, `--env`, `--env-from`, and `--driver-config-json`.
- `--label KEY=VALUE`: Add labels for later selection (repeatable)
- `--annotation KEY=VALUE`: Add non-secret metadata such as file paths (repeatable)
- `--env KEY=VALUE`: Set non-secret sandbox environment variables (repeatable); use `--provider` for credentials
- `--env-from KEY[=ENVVAR]`: Read a sandbox environment value from the CLI process environment without putting its value in arguments; use `--provider` to keep credentials hidden from the workload
- `--tty`: Allocate a retained PTY for the canonical main process
- `--restart-policy never|on-failure|always`: Select gateway-owned main-process restart behavior; `never` is the default
- `--approval-mode manual|auto`: Control handling of agent-authored policy proposals; `manual` is the default
- `--upload <PATH>[:<DEST>]`: Upload local files into the container working directory or an explicit destination
- `--no-git-ignore`: Disable `.gitignore` filtering for uploads
- `--no-keep`: Delete the sandbox after main output and the exit result drain
- `--detach`: Start the canonical main process without attaching
- `--forward [BIND_ADDRESS:]PORT`: Forward a local port and keep the sandbox alive
- `--editor vscode|cursor`: Open a remote editor after creation and keep the sandbox alive

If the driver rejects foreground attachment during create validation, use `--detach`.

`--detach` adds no attachment grace period. When the canonical process exits,
its terminal phase is reported immediately. A foreground create declares one
expected main-process SSH attachment; cleanup finalizes after that connection
closes naturally. With `--detach --no-keep`, the gateway owns the detached
process lifecycle and deletes the ephemeral sandbox after terminal reporting
finishes.

Do not combine `--upload` with a trailing main command. Uploads currently finish
after the canonical process starts; create a scratch sandbox and use
`sandbox exec`, or build the files into the image.

Create from a reusable workload template when several sandboxes should share
image, environment, sizing, or driver-specific configuration:

```bash
openshell sandbox template create gpu-kata \
  --image registry.example.com/agents/python:latest \
  --cpu 2 \
  --memory 4Gi \
  --gpu 1 \
  --driver-config-json '{"kubernetes":{"pod":{"node_selector":{"pool":"gpu"}}}}'

openshell sandbox create --name my-sandbox --template gpu-kata --provider my-github -- claude
```

Driver config is disabled by default. These template and one-off
`sandbox create --driver-config-json` examples require the administrator to set
`allow_driver_config = true` for the selected driver. This does not waive
resource admission: external attachments need administrator-controlled approval
labels on the actual resources, not sandbox labels. GPU device attachments
are temporarily exempt from labels; the public `--gpu` flag needs no driver
config opt-in. Consult the published gateway configuration reference before
changing admission settings; do not recommend disabling admission to bypass a
denial. Put driver config on a template only when it should be reused.

### Manage sandbox workload templates

```bash
openshell sandbox template create gpu-kata \
  --image registry.example.com/agents/python:latest \
  --cpu 2 \
  --memory 4Gi \
  --gpu 1 \
  --label team=runtime \
  --env FEATURE_FLAG=on
openshell sandbox template list
openshell sandbox template list --label-selector team=runtime
openshell sandbox template list --all-workspaces --output json
openshell sandbox template get gpu-kata
openshell sandbox template delete gpu-kata
```

Template `--image` accepts an OCI image reference. If omitted, the gateway
applies its default sandbox image when creating a sandbox from the template.
Create-time policy, providers, labels, uploads, forwarding, editor launch, and
the initial command stay on `sandbox create`.

### List and inspect sandboxes

```bash
openshell sandbox list
openshell sandbox list --selector team=agents --output json
openshell sandbox get my-sandbox
```

Most commands with an optional sandbox name use the last-used sandbox. Pass an explicit name in automation.

### Connect to a running sandbox

```bash
openshell sandbox connect my-sandbox
openshell sandbox connect my-sandbox --editor vscode
```

Attaches to the sandbox's existing canonical main process. Disconnecting leaves
that process running; reconnecting targets the same process instance and replays
recent output. If an established SSH transport is interrupted, such as when a
laptop sleeps and wakes, the CLI retries transient failures for up to 60 seconds
and reattaches to that same process. Use `sandbox exec --tty -- /bin/bash -l`
for a new shell. Press `Ctrl-D` or `Ctrl-P`, then `Ctrl-Q` to disconnect without
terminating main. OpenSSH's `~.` escape looks like transport loss and therefore
starts automatic recovery; after it reattaches, use `Ctrl-D` or `Ctrl-P`, then
`Ctrl-Q` to exit, or press `Ctrl-C` between retry attempts to cancel recovery.
When you own stdin, `Ctrl-C` interrupts the foreground process. In a read-only
attachment, `Ctrl-C` or `Ctrl-D` exits the viewer and leaves main and other
attachments running. Configure VS Code Remote-SSH with:

```bash
openshell sandbox ssh-config my-sandbox >> ~/.ssh/config
```

A writable attachment that finds another attachment holding stdin reports `attached read-only; retry input after the owner disconnects`. Automatic recovery can hit this when it reattaches before the supervisor closes the dead connection. The supervisor closes a connection 60 seconds after it last received bytes from it, which can be later than 60 seconds after the network failed if the relay buffered data. After the old owner disconnects or times out, send the input you meant to type next. If stdin is free, the attachment prints `input enabled` and forwards that input to the process, so do not probe with Enter or a prompt answer such as `y`. If nothing prints, the old connection still holds stdin. Input sent while the attachment was read-only never reaches the process, so send it again later. `Ctrl-C`, `Ctrl-D`, and `Ctrl-P` then `Ctrl-Q` still exit a read-only attachment instead of enabling input; enable input first if you need `Ctrl-C` to interrupt the process. Recovery never takes stdin from a healthy owner, and an explicitly read-only attachment stays read-only.

If `connect` reports `canonical main process already finished`, inspect the
result with `sandbox get`. A pending foreground attachment can still retrieve
retained output in `Completed` or `Error`; phase alone does not determine
whether attachment is available. A nonzero main-process exit under
`on-failure`, or any exit under `always`,
moves the sandbox to `Starting` during backoff and resource replacement. Connect
and exec commands resume after the new supervisor session makes it `Ready`.
An explicit `sandbox stop` cancels a pending restart.

### Upload and download files

```bash
# Upload local files to the sandbox working directory
openshell sandbox upload my-sandbox ./src

# Download a path relative to the sandbox working directory
openshell sandbox download my-sandbox output ./local-output
```

Uploads use bounded streaming and wait for sandbox input consumption; the 4 MiB process-input budget is not a total upload-size limit. Upgrade both the CLI and the supervisor runtime used by the sandbox. An older supervisor rejects the upload protocol before file data is sent. Failed or canceled uploads may leave incomplete files in the destination; check it before retrying or remove the partial files.

Uploads inside a Git work tree honor `.gitignore` by default and stop if Git filtering fails or selects no files. Sources confirmed to be outside a Git work tree upload without filtering, with a warning that `.gitignore` rules are not applied. Git must be available to determine whether filtering applies; broken or inaccessible repositories stop the upload. Add `--no-git-ignore` for an intentional unfiltered upload. This also applies to `sandbox create --upload`.

`sandbox create --upload` checks every upload locally before provisioning and creates no sandbox if one is rejected. If a transfer fails after provisioning, the sandbox remains running and earlier uploads may have completed. Retry with `sandbox upload` against that sandbox, or remove it with `sandbox delete`.

Uploads preserve symlinks, including dangling symlinks, instead of dereferencing their targets. A symlink source bypasses Git-aware filtering so the link itself is archived.

When the upload destination is omitted, the CLI discovers the remote working
directory. Uploading a named directory merges it into an existing directory of
the same name, overwriting matching entries without deleting unrelated entries.
Downloads accept paths relative to that working directory or absolute paths
within it.

### Execute a non-interactive command

```bash
openshell sandbox exec my-sandbox --workdir /workspace -- ls -la
openshell sandbox exec --name my-sandbox --env MODE=test -- cargo test
```

The sandbox is a positional name or `--name`, not both; omit it to use the
last-used sandbox. `--` is required and everything after it is the remote
command, so put options such as `--tty` before it.

`sandbox exec` starts an independent sibling process and streams output. After
stdout and stderr drain, it returns the remote command's exit code if delivery
succeeds. Output delivery failure instead returns exit code 74, even when the
command exited successfully. A descendant that keeps an inherited output pipe
open for more than 30 seconds after the command exits triggers that failure.
Check whether the command ran before retrying work with side effects. Use
`sandbox connect` to attach to the canonical main process.
Use `--env` only for non-secret values. Attach credentials to the sandbox with a
provider instead of passing API keys, tokens, or other secrets to `sandbox exec`.

### Change attached providers

```bash
openshell sandbox provider list my-sandbox
openshell sandbox provider list my-sandbox --output json
openshell sandbox provider attach my-sandbox my-github --wait --timeout 30
openshell sandbox provider status my-sandbox my-github --output json
openshell sandbox provider detach my-sandbox my-github --wait --timeout 30
```

Structured attachment output contains provider names, types, and sorted
credential and config key names. It never contains credential, handle, or
config values.

### View logs

```bash
# Recent logs
openshell logs my-sandbox

# Stream live logs
openshell logs my-sandbox --tail

# Filter by source and level
openshell logs my-sandbox --tail --source sandbox --level warn

# Logs from the last 5 minutes
openshell logs my-sandbox --since 5m
```

### Delete sandboxes

```bash
openshell sandbox delete my-sandbox
openshell sandbox delete sandbox-1 sandbox-2 sandbox-3   # Multiple at once
openshell sandbox delete --all
```

`deletion accepted` means cleanup is still pending. Inspect the sandbox until
it disappears before assuming completion. An already-absent sandbox succeeds;
missing workspaces and authorization failures remain errors. Do not blindly
retry by name if another process might have recreated that name.

### Stop and start sandboxes

Use stop to halt compute while retaining the sandbox and its persistent
workspace:

```bash
openshell sandbox stop [name]
openshell sandbox start [name]
```

Both commands default to the last-used sandbox. Stop stops background
forwards and waits for `Stopped`; start waits for `Ready`. Connect, exec,
file transfer, forwarding, and exposed services are unavailable while
stopped or completed. Starting a retained `Completed` or
`Error/MainProcessFailed` sandbox launches a fresh canonical-main instance and
invalidates SSH sessions from the previous runtime generation. Delete remains
the operation that removes retained state.

Before updating a retained `Completed` or `Error/MainProcessFailed` sandbox,
run `sandbox stop`. It cleans up compute and transitions to `Stopped`, retaining
the exit code until the next start. If the terminal sandbox's compute resource
is already gone, stop succeeds and preserves its terminal phase and exit code;
configuration updates require retained compute.

The sandbox's SSH host identity survives stop/start and runtime restarts.
API clients can read its public fingerprint from the sandbox resource or
SSH-session response and pin it to the sandbox ID. Recreating a deleted
sandbox, even under the same name, creates a different identity. See the
[sandbox SSH documentation](https://docs.nvidia.com/openshell/latest/how-it-works/sandboxes/overview.md)
for verification behavior and release compatibility.

For an infrastructure `Error` on a backend that supports restarting stopped sandboxes, fix the reported cause, run `sandbox stop`, and wait for it to succeed before running `sandbox start`. This retains the sandbox and persistent workspace but cannot recover deleted resources or storage. For a provisioning timeout, wait for cleanup to finish, then run `sandbox start` directly.

### Suspend and resume sandboxes

On a gateway whose compute driver and isolation backend support it, suspend
freezes a `Ready` sandbox and retains its memory state:

```bash
openshell sandbox suspend [name]
openshell sandbox resume [name]
```

Suspend waits for `Suspended`, then stops background forwards. A rejected
suspend leaves forwards running. Resume restores the state in a new runtime
generation and waits for `Ready`. A gateway without
support rejects suspend with `FAILED_PRECONDITION`. Resume fails when retained
state cannot be restored; use `sandbox start` for an explicit clean boot. `sandbox start`,
`sandbox stop`, and `sandbox delete` on a suspended sandbox discard the
retained memory state.

### Change a stopped sandbox's workload image

Do not invent a `sandbox update` command or use delete/create to change an
existing sandbox's configuration. The separate
`openshell.v1.SandboxUpdates/UpdateSandbox` RPC uses the same gateway listener
and authentication as `OpenShell`. It defaults to disabled; the operator must
complete the published
[activation checklist](https://docs.nvidia.com/openshell/latest/kubernetes/high-availability#activate-sandbox-updates)
before enabling `enable_sandbox_updates`. Keep it false during a rolling
upgrade and never enable it merely to bypass a failed compatibility check.
After activation, image, command, and environment updates initially support only
stopped Kubernetes sandboxes; other drivers return `UNIMPLEMENTED` for those
fields. Metadata-only updates also support stopped sandboxes on other drivers. Stop and
wait for `Stopped`, read the sandbox's current resource version through
`GetSandbox`, call raw `UpdateSandbox` with the named workspace, sandbox name,
selected image, command, environment overrides, labels or annotations, and required nonzero `expected_resource_version`, then start after
success. Rust SDK callers use `client.raw_sandbox_updates_fresh()`; generated
clients use `SandboxUpdates`, not the unchanged `OpenShell` service. There is no
curated SDK update method. The sandbox identity, Kubernetes
custom resource, and persistent volume claim remain; the existing workspace is
not reseeded and trusted runtime images do not change. Omitted update fields are
unchanged; supplied lists and maps replace their user-owned values, including
explicitly empty values. Template environment defaults still apply. System metadata
is protected; top-level labels and annotations do not update pod metadata.
Combined configuration changes require the configuration-update driver capability
and a uniformly upgraded gateway deployment. Metadata-only updates need no
driver capability and preserve the retention annotation.

For an image that fails to start and reaches a provisioning timeout, wait for
cleanup completion and settlement of the original driver operation, then run
`sandbox stop` to obtain `Stopped` before correcting the image. This retains the
timeout diagnostic and storage and does not bypass pending cleanup.

An operation-pending error blocks start, stop, and provisioning retry. The gateway
limits preflight and each accepted update attempt to one minute each. A timeout
after acceptance preserves pending intent for recovery; it does not imply rollback.
The gateway retries automatically even when new updates are disabled. Repeated automatic
failures back off up to 15 minutes per gateway; restarting a gateway resets the delay.
To resume immediately,
read a fresh resource version and call `UpdateSandbox` with no selected fields;
the gateway loads the stored targets. Use a new request ID or no ID for this
explicit resume. An unresolved original ID returns uncertainty, and its payload
must not change. Explicit delete can reclaim a sandbox whose update cannot
complete, including its storage. See the published
[image update workflow](https://docs.nvidia.com/openshell/latest/how-it-works/sandboxes/overview#update-the-image-of-a-stopped-sandbox)
and [API errors](https://docs.nvidia.com/openshell/latest/sdk/api-errors).

---

## Workflow 4: Policy Iteration Loop

This is the most important multi-step workflow. It enables a tight feedback cycle where sandbox policy is refined based on observed activity.

**Key concept**: Policies have static fields (immutable after activation: `filesystem_policy`, `landlock`, `process`) and two dynamic fields: `network_policies` and `network_middlewares`. Both dynamic fields can be updated without recreating the sandbox when the selected compute driver supports live policy updates. Drivers without the standard supervisor fetch revisions through the sandbox configuration API and report whether they loaded them.

If startup reports `ConfigurationInvalid`, inspect `openshell sandbox get` and
repair the complete policy or provider set through the gateway. The workload
has not started on its first activation, so static fields can also be replaced
during this initial repair. A previously activated sandbox retains static-field
restrictions while restart admission is pending or rejected.
Before the gateway's 300-second repair window expires, successful validation
completes startup in place. Effective stored configuration changes and their
first failed load reset that window; repeated failures do not. After
`ProvisioningTimedOut`, inspect the retained record and cleanup status, repair
configuration, and explicitly run `sandbox start` once cleanup completes. A CLI
wait timeout is separate from this gateway deadline. Follow the
published [policy repair guidance](https://docs.nvidia.com/openshell/latest/how-it-works/policies/overview)
and confirm current replacement/detach syntax with installed CLI help.

An endpoint with omitted `protocol` retains explicit-proxy behavior. Explicit
`protocol: tcp` requests policy DNS and transparent TCP and currently requires
the Docker or Podman runtime; unsupported runtimes reject the policy before starting the
workload rather than activating only part of the network contract.

```
Create sandbox with initial policy
        │
        ▼
   Monitor logs ◄──────────────────┐
        │                          │
        ▼                          │
  Observe denied actions           │
        │                          │
        ▼                          │
  Pull current policy              │
        │                          │
        ▼                          │
  Modify policy YAML               │
  (use generate-sandbox-policy)    │
        │                          │
        ▼                          │
  Push updated policy              │
        │                          │
        ▼                          │
  Verify reload succeeded ─────────┘
```

### Step 1: Create sandbox with initial policy

```bash
openshell sandbox create --name dev --from registry.example.com/your-org/claude-agent:latest --policy ./initial-policy.yaml -- claude
```

Sandboxes stay alive by default for iteration. Add `--no-keep` only when the sandbox should be deleted automatically after the initial session.

### Step 2: Monitor logs for denied actions

In a separate terminal or as the agent:

```bash
openshell logs dev --tail --source sandbox
```

Look for `DENIED` log lines. `NET:OPEN [MED] DENIED` marks a blocked connection, and `HTTP:<METHOD> [MED] DENIED` marks a blocked request. Policy events are INFO-level log records, so do not add `--level warn`. The logs include:

- **Destination host and port** (what was blocked)
- **Binary path** (which process attempted the connection)
- **Deny reason** (why it was blocked)

### Step 3: Pull the current policy

```bash
set -o pipefail
openshell policy get dev --base | sed '1,/^---$/d' > current-policy.yaml
```

`--base` returns the editable policy without provider-composed entries; OpenShell composes attached provider rules separately. The command prints revision details, a `---` line, and then the policy YAML. The `sed` expression keeps only the YAML, because `policy set` cannot parse the revision details. Use `--full` only to inspect the effective policy, not as input to `policy set`.

### Step 4: Modify the policy

Edit `current-policy.yaml` to allow the blocked actions. **For policy content authoring, delegate to the `generate-sandbox-policy` skill.** That skill handles:

- Network endpoint rule structure
- L4 vs REST, WebSocket, JSON-RPC, and MCP L7 policy decisions
- Access presets (`read-only`, `read-write`, `full`)
- TLS termination configuration
- Enforcement modes (`audit` vs `enforce`)
- Binary matching patterns
- Ordered `network_middlewares`, host selection, HTTP request/response and WebSocket bindings, and `fail_open` or `fail_closed` behavior

`network_policies` and `network_middlewares` can be modified at runtime when the selected compute driver supports live policy updates. Use `--wait` to verify that the active runtime loaded the revision; do not infer enforcement from the gateway accepting the update. If `filesystem_policy`, `landlock`, or `process` need changes, the sandbox must be recreated. Built-in middleware such as `openshell/regex` needs no gateway registration. An operator-run middleware must already be registered under `[[openshell.supervisor.middleware]]`; changing that static registration requires a gateway restart.

Middleware can inspect HTTP requests, HTTP responses, or client WebSocket text
messages when the implementation advertises the matching binding. The built-in
`openshell/regex` supports request bodies and client WebSocket text messages.
Use the `generate-sandbox-policy` skill to choose attachments and failure policy,
and `debug-openshell-cluster` to investigate middleware failures.

### Step 5: Push the updated policy

```bash
openshell policy set dev --policy current-policy.yaml --wait
```

The gateway validates the complete effective candidate—including attached
provider-profile policy—before it stores a direct update, incremental merge,
approved proposal, provider attachment, or profile update that affects attached
sandboxes. An ambiguity failure returns `FAILED_PRECONDITION`; the rejected
candidate does not create a policy revision or partially update affected
sandboxes. The same fail-closed response applies when `credential_signing`
does not have an attached AWS profile whose credential boundary covers the
endpoint, or an explicit binding to an endpointless AWS profile. Fix the
conflicting endpoint selectors or credential source and submit again.

The `--wait` flag blocks until the sandbox confirms the policy is loaded (polls every second). Exit codes:

- **0**: Policy loaded successfully
- **1**: Policy load failed
- **124**: Timeout (default 60 seconds)

### Step 6: Verify the update

```bash
openshell policy list dev
```

Check that the latest revision shows status `loaded`. If `failed`, check the error column for details.

### Step 7: Repeat

Return to Step 2. Continue monitoring logs and refining the policy until all required actions are allowed and no unnecessary permissions exist.

### Policy revision history

View all revisions to understand how the policy evolved:

```bash
openshell policy list dev --page-size 50
openshell policy list dev --output json
```

Fetch a specific historical revision:

```bash
openshell policy get dev --rev 3 --full
```

Gateway-global policy commands use `--global` and require confirmation unless `--yes` is supplied:

```bash
openshell policy get --global --full
openshell policy set --global --policy ./global-policy.yaml
openshell policy list --global
openshell policy delete --global
```

Avoid `--yes` during interactive work. A global policy locks policy control for all sandboxes on the gateway.

### Review agent-authored rule proposals

Sandboxes created with `--approval-mode manual` place every proposal in the review inbox. `auto` approves only valid effective-policy candidates with an empty prover delta; findings still require review. The CLI binds approval to the candidate's current review token. If live policy, provider, or credential inputs change, approval leaves the chunk pending with a refreshed candidate and requires a fresh review.

```bash
openshell rule get dev --status pending
openshell rule approve dev --chunk-id <chunk-id>
openshell rule reject dev --chunk-id <chunk-id> --reason "too broad"
openshell rule history dev
```

Review the proposed scope, candidate hash, prover findings, and application errors before approval. Treat `rule approve-all --include-security-flagged` as a high-risk bulk action.

`validation unavailable` blocks approval until the gateway can analyze both the current and proposed policies. It is not an accepted-risk finding.

---

## Workflow 5: BYOC (Bring Your Own Container)

Build a custom container image and run it as a sandbox.

### Create a sandbox from a pre-built image

```bash
docker build -t my-app:latest .
openshell sandbox create --from my-app:latest --name my-app
```

The `--from` flag accepts an explicit OCI image reference such as `myregistry.com/img:tag`. It does not expand catalog aliases. Build local Dockerfiles first with the same container engine as the local gateway, then pass the image tag.

Use `docker build -t my-app:latest` for Docker gateways. For Podman gateways, use `podman build -t localhost/my-app:latest` and pass `localhost/my-app:latest` to `--from`. For remote gateways, push the image to a registry reachable by the gateway.

For Docker and Podman gateways, custom images should declare a non-root OCI
`USER`. Images without one run as numeric UID and GID `1000`. Each explicit `process.run_as_user` or `process.run_as_group` policy
field wins independently; omitted fields fall back to the image declaration.
Explicit numeric fields may use any UID/GID from `1` through
`4294967294`; `0` is root and `4294967295` is the invalid identity sentinel.
Warn users that low IDs can inherit permissions from matching accounts, image
files, mounted volumes, or devices.

### Forward ports

```bash
# Foreground (blocks)
openshell forward start 8080 my-app

# Background (returns immediately)
openshell forward start 8080 my-app -d
```

The service is now reachable at `localhost:8080`.
CLI forwards ignore SSH multiplexing and automatic backgrounding settings in the
user's SSH config. Only background forwards are tracked by `forward list` and
managed by `forward stop`; foreground forwards end when the command exits.

Manage or iterate on the sandbox:

```bash
openshell forward list
openshell forward stop 8080 my-app
openshell sandbox delete my-app
openshell sandbox create --from my-app:latest --name my-app --forward 8080
```

Use structured output when automation needs the tracked forward metadata and
validated process state:

```bash
openshell forward list --output json
```

Each record includes `workspace`, `sandbox`, `bind_address`, `port`, `pid`, and
`alive`. The `alive` boolean validates the workspace-scoped sandbox and tracked
process identity; it does not probe the forwarded socket.

Create and forward in one command:

```bash
openshell sandbox create --from my-app:latest --forward 8080 -- ./start-server.sh
```

The `--forward` flag starts a background port forward before the command runs.

## Workflow 6: Agent-Assisted Sandbox Session

Support a human working in a sandbox while an agent monitors activity and refines the policy in parallel.

Create the sandbox and keep it alive:

```bash
openshell sandbox create \
  --name work-session \
  --provider github \
  --provider claude \
  --policy ./dev-policy.yaml
```

Tell the user to connect in another shell:

```bash
openshell sandbox connect work-session
openshell sandbox connect work-session --editor vscode
```

Monitor denied activity:

```bash
openshell logs work-session --tail --source sandbox
```

When denied actions appear:

1. Prefer incremental updates for additive network changes:
   `openshell policy update work-session --add-endpoint api.github.com:443:read-only:rest:enforce --binary /usr/bin/gh --wait`
   `openshell policy update work-session --rule-name allow_api_github_com_443 --binary /usr/bin/gh --add-allow 'api.github.com:443:POST:/repos/*/issues' --wait`

   A rule authorizes every binary it lists to reach every endpoint it lists, so
   an update that adds a binary or an endpoint to an existing rule must declare
   that rule's whole binary and endpoint scope. The gateway rejects an update
   that would grant a binary-to-endpoint pair the update never asked for, and
   the error names the binaries still missing. To grant one binary access to
   only part of a rule's endpoints, send the narrow authorization under its own
   `--rule-name`; it stays on its own rule instead of folding into the broader
   one.

   `--add-allow` and `--add-deny` require `--rule-name` and the complete binary scope through repeated `--binary` or explicit `--any-binary`. Declare every port on the endpoint in the operation, for example `api.example.com:443,8443:POST:/admin`. Use `--endpoint-path` to disambiguate endpoints within the selected rule; an explicitly empty path selects an endpoint without a path selector. The gateway rejects missing or mismatched scope before persistence. Inspect the current policy and confirm the intended affected scope; do not automatically fill declarations from current policy just to make a rejection pass.
2. Use full YAML replacement for broad network changes or settings that
   `policy update` cannot express, including any change that would otherwise
   require restating a large existing scope. Filesystem, Landlock, and process
   changes still require recreating the sandbox:
   `openshell policy get work-session --base | sed '1,/^---$/d' > policy.yaml`
   Modify the policy with the `generate-sandbox-policy` skill.
   `openshell policy set work-session --policy policy.yaml --wait`
3. Verify with `openshell policy list work-session`.

The user does not need to disconnect. Policy updates are hot-reloaded; `--wait` blocks until the sandbox confirms the revision or the timeout expires. Delete the sandbox when the session ends:

```bash
openshell sandbox delete work-session
```

