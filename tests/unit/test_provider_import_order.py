"""Regression tests for Cloudmesh provider import-order independence."""

import os
import subprocess
import sys

import pytest


IMPORT_CASES = {
    "providers_first": """
from cloudmesh.ai.vm.providers import PROVIDER_MAP
""",
    "libcloud_first": """
from cloudmesh.ai.vm.LibcloudManager import LibcloudManager
from cloudmesh.ai.vm.providers import PROVIDER_MAP
""",
    "cloudbase_first": """
from cloudmesh.ai.vm.CloudBaseManager import CloudBaseManager
from cloudmesh.ai.vm.providers import PROVIDER_MAP
""",
    "cli_first": """
from cloudmesh.ai.command import cmx
from cloudmesh.ai.vm.providers import PROVIDER_MAP
""",
}


@pytest.mark.parametrize("order", IMPORT_CASES)
def test_provider_registration_independent_of_import_order(order):
    script = IMPORT_CASES[order] + """
from cloudmesh.ai.command import cmx

expected = {
    "multipass", "openstack", "jetstream", "chameleon",
    "aws", "azure", "google", "wsl2", "vbox", "lima",
}

assert expected.issubset(PROVIDER_MAP), (
    f"Missing providers: {expected - set(PROVIDER_MAP)}"
)

vm = cmx.commands.get("vm")
assert vm is not None, "VM command group missing"
assert "doctor" in vm.commands, "VM Doctor command missing"
"""

    env = os.environ.copy()

    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )

    assert result.returncode == 0, (
        f"Import order: {order}\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )
