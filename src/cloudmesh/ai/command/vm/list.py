# test comment
import click

from cloudmesh.ai.command._shared.context import (
    get_active_provider,
    vm_options,
)
from cloudmesh.ai.command._shared import ui
from cloudmesh.ai.command._shared.exceptions import handle_errors
from cloudmesh.ai.command._shared.ui import render_table

import json
import yaml
from cloudmesh.ai.command._shared.context import state


# ---------------------------------------------------------------------------
# Click command group for ``cmx vm list`` and related sub‑commands.
# ---------------------------------------------------------------------------
@click.group(name="list", invoke_without_command=True)
@click.option(
    "--date",
    "--data",
    "as_date",
    is_flag=True,
    help="Include creation timestamp and age columns (may be slower)",
)
@click.pass_context
def list_group(ctx, as_date: bool = False):
    """VM list command group.

    When invoked without a sub‑command (e.g. ``cmx vm list``) we default to the
    ``list_vms`` command, preserving the original CLI behaviour expected by the
    smoke tests.
    """
    # If no sub‑command is provided, invoke the primary ``list_vms`` implementation.
    if ctx.invoked_subcommand is None:
        ctx.invoke(list_vms, as_date=as_date)


def _render_vms(cloud_name, vms, include_date: bool = False):
    """Render VM list output using the shared Rich ``render_table`` helper.

    The original (pre‑refactor) implementation displayed a Rich table with a
    frame/box, which is the format expected by downstream consumers and the
    documentation.  We've now extended the table with two new columns:

    * ``Created`` – the absolute timestamp when the VM was created (ISO‑8601).
    * ``Age`` – a human‑readable duration representing the time elapsed since
      creation (e.g. ``2d 3h 15m``).

    Providers that do not supply a ``created`` field will simply display empty
    values for these columns.
    """
    if not vms:
        return False

    from datetime import datetime, timezone

    def _humanize_delta(delta):
        """Return a compact human‑readable string for a ``datetime.timedelta``.

        Example: ``2d 4h 5m``. Zero values are omitted for brevity.
        """
        total_seconds = int(delta.total_seconds())
        days, rem = divmod(total_seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, seconds = divmod(rem, 60)
        parts = []
        if days:
            parts.append(f"{days}d")
        if hours:
            parts.append(f"{hours}h")
        if minutes:
            parts.append(f"{minutes}m")
        if not parts:
            parts.append(f"{seconds}s")
        return " ".join(parts)

    # Column definitions – prepend a marker column for the last VM.
    last_vm_name = state.get_last_vm(cloud_name)
    headers = ["", "Name", "Status", "IP", "Image", "Flavor", "TTL", "Networks"]
    if include_date:
        headers.extend(["Created", "Age"])
    rows: list[list[str]] = []
    for vm in vms:
        name = getattr(vm, "name", vm.get("name") if isinstance(vm, dict) else "Unknown")
        status = getattr(vm, "status", vm.get("status") if isinstance(vm, dict) else "Unknown")
        ip = getattr(vm, "ip", vm.get("ip") if isinstance(vm, dict) else "Unknown")
        image = getattr(vm, "image", vm.get("image") if isinstance(vm, dict) else "Unknown")
        flavor = getattr(vm, "flavor", vm.get("flavor") if isinstance(vm, dict) else "Unknown")
        ttl = getattr(vm, "ttl", vm.get("ttl") if isinstance(vm, dict) else "N/A")
        networks = getattr(
            vm,
            "networks",
            vm.get("networks") if isinstance(vm, dict) else "Unknown",
        )
        if isinstance(networks, (list, tuple)):
            networks = ", ".join(str(n) for n in networks)

        # Creation timestamp handling – only when the ``--date`` flag is used.
        if include_date:
            created_raw = getattr(vm, "created", vm.get("created") if isinstance(vm, dict) else None)
            if isinstance(created_raw, datetime):
                created_dt = created_raw
            elif isinstance(created_raw, str):
                try:
                    created_dt = datetime.fromisoformat(created_raw)
                except Exception:
                    created_dt = None
            else:
                created_dt = None
            created_str = created_dt.isoformat(sep=" ", timespec="seconds") if created_dt else ""
            age_str = _humanize_delta(datetime.now(timezone.utc) - created_dt) if created_dt else ""
        else:
            created_str = ""
            age_str = ""

        marker = "*" if name == last_vm_name else ""
        row = [
            marker,
            str(name),
            str(status),
            str(ip),
            str(image),
            str(flavor),
            str(ttl),
            str(networks),
        ]
        if include_date:
            row.extend([str(created_str), str(age_str)])
        rows.append(row)

    # Title includes the provider name for clarity.
    title = f"VMs on {cloud_name}"
    # Prevent the "Name" column from being truncated or wrapped, ensuring the
    # full VM identifier is preserved in CLI output.
    render_table(title, headers, rows, no_wrap=["Name"])
    return True


@list_group.command(name="vms")
@click.pass_context
@click.option("--json", "as_json", is_flag=True, help="Output in JSON format")
@click.option(
    "--yaml",
    "as_yaml",
    is_flag=True,
    help="Output in YAML format (default is formatted table)",
)
@click.option(
    "--date",
    "--data",
    "as_date",
    is_flag=True,
    help="Include creation timestamp and age columns (may be slower)",
)
@vm_options
@handle_errors
def list_vms(
    ctx: click.Context,
    as_json: bool = False,
    as_yaml: bool = False,
    as_date: bool = False,
    **kwargs,
):
    """List VMs."""
    all_flag = getattr(ctx.obj, "list_all", False)
    if all_flag:
        from cloudmesh.ai.command._shared.context import state
        from cloudmesh.ai.vm.providers import PROVIDER_MAP, get_provider

        config = state.config
        configured_clouds = config.clouds if config else {}

        any_vms = False
        all_vms_data = {}
        for cloud_name in sorted(PROVIDER_MAP.keys()):
            cloud_cfg = configured_clouds.get(cloud_name)
            is_enabled = False
            if cloud_cfg:
                if hasattr(cloud_cfg, "enabled"):
                    is_enabled = cloud_cfg.enabled
                elif isinstance(cloud_cfg, dict):
                    is_enabled = cloud_cfg.get("enabled", False)

            if not is_enabled:
                continue

                try:
                    provider = get_provider(cloud_name)
                    # Enable optional date handling on the provider if requested.
                    if hasattr(provider, "include_date"):
                        provider.include_date = as_date
                    # Prefer the legacy ``list`` method for compatibility with mocks.
                    if hasattr(provider, "list") and callable(provider.list):
                        vms = provider.list()
                    else:
                        list_fn = getattr(provider, "list_instances", None)
                        vms = list_fn() if callable(list_fn) else []
                    if vms:
                        if as_json:
                            all_vms_data[cloud_name] = vms
                        if _render_vms(cloud_name, vms, include_date=as_date):
                            any_vms = True
                except Exception as e:
                    ui.console.print(f"Could not list VMs for provider {cloud_name}: {e}")

        if as_json:
            ui.console.print(json.dumps(all_vms_data, indent=4))
            return
        if as_yaml:
            yaml_str = yaml.safe_dump(all_vms_data, sort_keys=False, default_flow_style=False)
            ui.console.print(yaml_str)
            return

        if not any_vms:
            ui.console.print("No VMs found on any enabled providers.")
            return

    provider = get_active_provider(ctx)
    cloud_name = provider.cloud_name
    # Propagate the ``--date`` flag to the provider if it supports it.
    if hasattr(provider, "include_date"):
        provider.include_date = as_date
    if hasattr(provider, "list") and callable(provider.list):
        vms = provider.list()
    else:
        list_fn = getattr(provider, "list_instances", None)
        vms = list_fn() if callable(list_fn) else []
    if as_json:
        ui.console.print(json.dumps({cloud_name: vms}, indent=4))
        return
    if as_yaml:
        yaml_str = yaml.safe_dump({cloud_name: vms}, sort_keys=False, default_flow_style=False)
        ui.console.print(yaml_str)
        return

    if not _render_vms(cloud_name, vms, include_date=as_date):
        ui.console.print(f"No VMs found on {cloud_name}.")


@list_group.command(name="regions")
@click.pass_context
@vm_options
@handle_errors
def list_regions(ctx: click.Context, **kwargs):
    """List regions."""
    provider = get_active_provider(ctx)
    # Check if provider has list_regions, otherwise fallback to a generic message
    if hasattr(provider, "list_regions"):
        regions = provider.list_regions()
        if regions:
            render_table("Regions", ["Region Name"], [[r] for r in regions])
        else:
            # Use the shared UI console to report the absence of regions.
            ui.console.print("No regions found.")
    else:
        # Provide a clear message via the UI console when the provider does not support region listing.
        ui.console.print("Region listing not supported by this provider.")


# To make 'cmx vm list' work, we register the group as 'cmd'
cmd = list_group
