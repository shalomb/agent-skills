# Host Installation & Systemd Service Reference (Debian/Ubuntu + Podman)

This reference documents the setup for running an OpenShell local development gateway on Debian/Ubuntu with Podman and systemd.

## Debian Package Layout (`openshell_*.deb`)

The official `.deb` package installs:
- `/usr/bin/openshell` (CLI client)
- `/usr/bin/openshell-gateway` (Gateway daemon)
- `/usr/bin/openshell-prover` (Policy verification prover)
- `/usr/libexec/openshell/openshell-driver-vm` (VM driver backend)
- `/usr/lib/systemd/user/openshell-gateway.service` (Systemd user service definition)

Package installation:
```bash
sudo dpkg -i openshell_<version>_<arch>.deb
```

## Systemd User Service Configuration

The packaged unit `/usr/lib/systemd/user/openshell-gateway.service` has the following lifecycle:
```ini
[Unit]
Description=OpenShell Gateway
Documentation=https://github.com/NVIDIA/OpenShell
After=default.target

[Service]
Type=simple
StateDirectory=openshell/gateway
Environment=OPENSHELL_LOCAL_TLS_DIR=%h/.local/state/openshell/tls
EnvironmentFile=-%E/openshell/gateway.env
ExecStartPre=/usr/bin/openshell-gateway config preflight
ExecStartPre=/usr/bin/openshell-gateway generate-certs --output-dir ${OPENSHELL_LOCAL_TLS_DIR} --server-san host.openshell.internal
ExecStart=/usr/bin/openshell-gateway
Restart=on-failure
RestartSec=5s
PrivateTmp=true
UMask=0077

[Install]
WantedBy=default.target
```

### Passing the Gateway Config File

To point the systemd unit to a custom configuration file, populate `%E/openshell/gateway.env` (`~/.config/openshell/gateway.env`):

```bash
cat <<'EOF' > ~/.config/openshell/gateway.env
OPENSHELL_GATEWAY_CONFIG=/home/unop/.config/openshell/gateway.toml
EOF
```

### Local Dev Gateway Configuration (`gateway.toml`)

For rootless Podman without TLS or OIDC in local development:

```toml
[openshell]
version = 2

[openshell.gateway]
bind_address = "127.0.0.1:17670"
log_level = "info"
compute_driver = "podman"
disable_tls = true

[openshell.gateway.auth]
allow_unauthenticated_users = true

[openshell.drivers.podman]
image_pull_policy = "if_not_present"
network_name = "podman"
grpc_endpoint = "http://host.containers.internal:17670"
```

Key points learned:
1. `version = 2` under `[openshell]` is mandatory. The parser strictly checks config schema version.
2. If `disable_tls = true` and no OIDC/mTLS is configured, `[openshell.gateway.auth] allow_unauthenticated_users = true` is required or the gateway preflight refuses to start.
3. If using rootless Podman, ensure `podman.socket` is enabled: `systemctl --user enable --now podman.socket`.

### Enabling and Verifying Gateway

```bash
systemctl --user daemon-reload
systemctl --user enable --now openshell-gateway.service
systemctl --user status openshell-gateway.service
```

Register local gateway with the CLI:
```bash
openshell gateway add http://127.0.0.1:17670 --local --name local
openshell status
openshell whoami
```
