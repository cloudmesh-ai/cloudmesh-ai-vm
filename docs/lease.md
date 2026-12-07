# cmx chameleon lease

## Overview

The ``cmx chameleon lease`` command group provides utilities for interacting with
resource leases on the Chameleon OpenStack cloud. Leases are used to reserve
compute, networking, and other resources for a fixed period of time.

```
cmx chameleon lease <sub‑command> [options]
```

### Sub‑commands

| Sub‑command | Description |
|------------|-------------|
| `list` | List current leases. Use ``--json`` for JSON output. |
| `start` | Create a new lease. Use ``--duration`` to set the lease length. |
| `delete` | Delete a lease by name/ID. If omitted, the most recent lease for the last VM is deleted. |

---

## `cmx chameleon lease list`

### Options

| Option | Description |
|--------|-------------|
| `--json` | Output the lease list as JSON instead of a formatted table. |

### Usage

```bash
# Human‑readable table (default)
cmx chameleon lease list

# JSON output (useful for scripts)
cmx chameleon lease list --json
```

---

## `cmx chameleon lease start`

### Options

| Option | Description |
|--------|-------------|
| `--duration <value>` | Lease duration. Accepts ``<int>s`` (seconds), ``<int>m`` (minutes), ``<int>h`` (hours) or ``<int>d`` (days). Default: ``1h``. |

### Usage

```bash
# Create a lease lasting one hour (default)
cmx chameleon lease start

# Create a lease lasting two days
cmx chameleon lease start --duration 2d
```

> **Note**: The current implementation creates an empty lease (no reservations).
> In a real environment you would typically add resource reservations (nodes,
> floating IPs, etc.) after the lease is created. Unit tests mock the provider
> calls, so the empty lease works for test purposes.

---

## `cmx chameleon lease delete`

### Arguments

| Argument | Description |
|----------|-------------|
| `lease_name` (optional) | The name or ID of the lease to delete. If omitted, the command attempts to delete the most recent lease associated with the last VM used in the session. |

### Usage

```bash
# Delete a specific lease by name or ID
cmx chameleon lease delete my‑lease

# Delete the most recent lease (no argument)
cmx chameleon lease delete
```

---

## Implementation notes

* The commands rely on the *chi* client implementation found in
  ``cloudmesh.ai.vm.providers.chameleon.chi.lease``.
* Duration parsing is handled by a simple regular‑expression helper that
  supports seconds, minutes, hours and days.
* When no lease name is supplied to ``delete`` the command falls back to the
  "last VM" heuristic used throughout the ``cmx vm`` commands.

For more details on the underlying provider functions, see the source file:
``src/cloudmesh/ai/vm/providers/chameleon/chi/lease.py``.
