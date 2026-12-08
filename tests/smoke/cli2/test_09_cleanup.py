import pytest

import os
import yaml
from tests.smoke.cli2.cli_step_helper import cli_step, run_cli
from tests.smoke.cli2.banner_signature import banner_signature
from tests.smoke.cli2.provider_params import ALL_PROVIDERS
from tests.smoke.cli2 import shared_state


@pytest.mark.parametrize("provider", ALL_PROVIDERS, indirect=True)
@banner_signature
def test_stop_and_delete(provider):
    """Phase E – stop and delete the VM, ensuring a clean environment."""
    cfg = shared_state.state.get("config_path")
    runner = shared_state.state.get("runner")
    vm_name = shared_state.state.get("vm_name")
    if not cfg or not runner or not vm_name:
        pytest.skip("VM not started; cleanup phase requires a running VM")

    # Stop the VM.
    with cli_step("Stop VM", timer_name="stop") as step:
        result = run_cli(cfg, runner, "stop", vm_name)
        step.debug("stop output:", result)
    assert result.exit_code == 0

    # Delete the VM.
    with cli_step("Delete VM", timer_name="delete") as step:
        result = run_cli(cfg, runner, "delete", vm_name)
        step.debug("delete output:", result)
    assert result.exit_code == 0

    # Verify the VM is no longer listed.
    with cli_step("Verify VM removal", timer_name="verify_remove") as step:
        result = run_cli(cfg, runner, "list")
        step.debug("list after delete output:", result)
    assert result.exit_code == 0
    assert vm_name not in result.output

    # ---------------------------------------------------------------------
    # Optionally clear the persisted reusable VM name.
    # If the user sets ``CLOUDMESH_CLI2_KEEP`` we leave the entry in the
    # temporary clouds.yaml so that subsequent runs can reuse the same VM.
    # Otherwise we remove the ``cli2_reuse_vm`` key to avoid stale references.
    # ---------------------------------------------------------------------
    if not os.getenv("CLOUDMESH_CLI2_KEEP"):
        try:
            with open(cfg, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            data.pop("cli2_reuse_vm", None)
            with open(cfg, "w", encoding="utf-8") as f:
                yaml.safe_dump(data, f)
        except Exception:
            # Silently ignore any issue – the test suite will simply start a new VM
            # on the next run if the persisted name cannot be cleared.
            pass

    # Clear shared state for the next provider run.
    shared_state.state.clear()
