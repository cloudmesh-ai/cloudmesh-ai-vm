import pytest
import subprocess
import tempfile
from pathlib import Path

from tests.smoke.cli2.cli_step_helper import cli_step, run_cli
from tests.smoke.cli2.banner_signature import banner_signature
from tests.smoke.cli2 import shared_state
from tests.smoke.cli2.provider_params import ALL_PROVIDERS


@pytest.mark.parametrize("provider", ALL_PROVIDERS, indirect=True)
@banner_signature
def test_key_upload_and_delete(provider, provider_info, cli_cfg, runner):
    """Phase C – upload a temporary SSH key and then delete it.

    The test runs only for providers that advertise ``has_key: True``. It creates a
    throw‑away RSA key pair, uploads the public key to the running VM, and finally
    deletes the key, asserting that both CLI commands exit with ``0``.
    """

    # Skip providers that do not support key management.
    if not provider_info.get("has_key", False):
        pytest.skip(f"{provider} does not support key management")

    # Retrieve the VM name created in the previous phase. If it is missing we skip
    # the test, as the key‑management phase requires a running VM that should have
    # been provisioned by the ``test_04_start`` phase.
    vm_name = shared_state.state.get("vm_name")
    if not vm_name:
        pytest.skip("VM not started; key‑management phase requires a running VM")

    key_name = f"{vm_name}-key"

    # Generate a temporary RSA key pair.
    with tempfile.TemporaryDirectory(prefix="cloudmesh_ssh_key_") as tmp_dir:
        private_key_path = Path(tmp_dir) / "id_rsa"
        subprocess.run(
            [
                "ssh-keygen",
                "-q",
                "-t",
                "rsa",
                "-b",
                "2048",
                "-f",
                str(private_key_path),
                "-N",
                "",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pub_key_path = f"{private_key_path}.pub"

        # ----------- Upload the public key -----------
        with cli_step("Upload SSH key", timer_name="key_upload") as step:
            result = run_cli(
                cli_cfg,
                runner,
                "key",
                "upload",
                pub_key_path,
                "--name",
                key_name,
            )
            step.debug("upload output:", result)
            assert result.exit_code == 0, result.output

        # ----------- Delete the uploaded key -----------
        with cli_step("Delete SSH key", timer_name="key_delete") as step:
            result = run_cli(
                cli_cfg,
                runner,
                "key",
                "delete",
                key_name,
            )
            step.debug("delete output:", result)
            assert result.exit_code == 0, result.output
