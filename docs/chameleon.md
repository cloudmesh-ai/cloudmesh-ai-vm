# cmx chameleon

## Overview

The `cmx chameleon` top‑level command group provides utilities that work with the
Chameleon OpenStack cloud.  At present it exposes a single sub‑command –
`limits` – which can display quota information or verify that enough resources
are available to start a new VM.

```
cmx chameleon <sub‑command> [options]
```

> **Note**: The group does not enforce any environment variables; each sub‑command
> takes responsibility for configuring the OpenStack client (e.g., by setting
> `OS_CLOUD=chameleon`).

---

## `cmx chameleon limits`

Show absolute quota limits for the Chameleon cloud, optionally verifying that a
new instance could be started.

### Options

| Option | Description |
|--------|-------------|
| `--verify` | Run a quota verification. The command checks critical resources (instances, CPU cores, RAM, floating IPs, keypairs, volumes) and exits with a non‑zero status if any are exhausted. |
| `--json`   | Print the raw limits as formatted JSON. |
| `--yaml`   | Print the raw limits as YAML. |

### Usage

```bash
# Show limits in a human‑readable table (default)
cmx chameleon limits

# Output limits as JSON
cmx chameleon limits --json

# Output limits as YAML
cmx chameleon limits --yaml

# Verify that a new VM can be started based on current quotas
cmx chameleon limits --verify
```

The command relies on the `openstack` CLI being installed and available in the
PATH. If the client is missing, a clear error message is shown.

---

For more information on other Chameleon commands, see the
[CLI Reference](cli.md).

---

## `cmx chameleon lease`

Manage resource leases on the Chameleon cloud. The command offers three
sub‑commands:

* **list** – Show current leases (human‑readable table or JSON with ``--json``).
* **start** – Create a new lease. Use ``--duration`` (e.g. ``30m``, ``1h`` or
  ``2d``) to control the lease length.
* **delete** – Remove a lease by name/ID. If no name is supplied the command
  attempts to delete the most recent lease associated with the last VM used in
  the session.

### Usage

```bash
cmx chameleon lease list [--json]
cmx chameleon lease start [--duration 1h]
cmx chameleon lease delete [<lease‑name>]
```

For a full description of options and examples, see the dedicated page:
[Lease Management](lease.md).
