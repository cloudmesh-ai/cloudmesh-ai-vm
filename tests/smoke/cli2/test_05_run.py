"""Phase D – Verify that the ``cmx vm run`` command can execute a simple
shell command on the active VM.

The test relies on the VM started in ``test_04_start.py``. The ``shared_state``
module stores the VM name, configuration path and ``CliRunner`` instance that
are reused across phases. If for any reason the VM name is missing we fail fast
with a clear message – the preceding phase should have created it.
"""

import re
import uuid

import pytest

from tests.smoke.cli2.cli_step_helper import cli_step, run_cli
from tests.smoke.cli2 import shared_state
from tests.smoke.cli2.provider_params import ALL_PROVIDERS
from tests.smoke.cli2.banner_signature import banner_signature
from tests.smoke.benchmark_helper import get_results_username
from cloudmesh.ai.command._shared.context import state


@pytest.mark.parametrize("provider", ALL_PROVIDERS, indirect=True)
@banner_signature
def test_vm_run_command(provider, provider_info, cli_cfg, runner):
    """Execute a trivial command (``echo hello``) on the VM via ``cmx vm run``.

    The command is deliberately simple and does not depend on any provider‑
    specific tools. It should succeed on every backend that implements the
    ``run_command`` method (Multipass, Lima, WSL2, VirtualBox, OpenStack, …).
    """

    # Retrieve the VM name that was stored by the ``test_04_start_and_list``
    # phase. If it is missing we abort – the smoke‑test lifecycle expects the
    # start phase to have run before this one.
    vm_name = shared_state.state.get("vm_name")
    # If the shared state does not contain the VM name (e.g., when the previous
    # phase was executed in a separate process), fall back to the persisted
    # ``last_vm`` entry managed by ``StateManager``. This avoids unnecessarily
    # creating a new VM when a valid one already exists.
    if not vm_name:
        # ``state`` is the ``StateProxy`` that wraps the global ``StateManager``.
        # It knows the active provider through the ``provider`` fixture.
        try:
            vm_name = state.get_last_vm(provider)
        except Exception:
            vm_name = None

    # If we still have no VM name, create a temporary one as a last‑resort.
    if not vm_name:
        # Fallback: start a VM on the fly. This mirrors the logic in the key-
        # management test but is rarely exercised in the normal test order.
        try:
            username = get_results_username(config_path=cli_cfg)
        except Exception:
            username = "smoke_test_user"
        vm_name = f"{username}-{provider}-{uuid.uuid4().hex[:6]}"
        result = run_cli(cli_cfg, runner, "start", vm_name)
        assert result.exit_code == 0, f"{provider} start failed: {result.output}"
        m = re.search(r"Successfully started VM ([\\w-]+)", result.output)
        if m:
            vm_name = m.group(1)
        # Record for any later phases.
        shared_state.state["vm_name"] = vm_name

    # Detailed debug for this test is now handled by the global ``debug_cli_test``
    # fixture, which prints the provider, config paths, last VM, and shared vm_name.
    # The explicit banner calls have been removed to avoid duplication.

    # ---------------------------------------------------------------------
    # Run the "hostname" command on the VM.
    # ---------------------------------------------------------------------
    # Construct the CLI arguments. ``run_cli`` will automatically print the exact
    # command being invoked via ``debug_utils.print_cli_command``.
    cli_args = ["run", vm_name, "hostname"]
    with cli_step(f"Running command on {vm_name}", timer_name="run") as step:
        result = run_cli(cli_cfg, runner, *cli_args)
        step.debug("run output:", result)

    assert result.exit_code == 0, f"cmx vm run failed: {result.output}"
    # The command output should contain the hostname of the VM, which is non‑empty.
    assert result.output.strip(), "Expected the hostname command to produce non‑empty output"
