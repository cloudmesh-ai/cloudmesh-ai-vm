"""Common fixtures for the ``cli2`` smoke‑test suite.

The fixtures defined here are used by every phase file.  ``runner`` provides a
``CliRunner`` instance, and ``cli_cfg`` creates a temporary ``clouds.yaml`` that
contains only the minimal configuration for the provider being exercised.
"""

import os
import yaml
import subprocess
import json
import pytest
from click.testing import CliRunner

# setup_cli_config import removed – unused in this fixture.
from .provider_params import PROVIDER_DEFAULTS

# ---------------------------------------------------------------------------
# Global debugging fixture for all CLI smoke tests.
# ---------------------------------------------------------------------------
from cloudmesh.ai.command._shared.context import state
from tests.smoke.cli2 import shared_state
from .debug_utils import debug_info

# ---------------------------------------------------------------------------
# Global test environment – make output deterministic for CI.
# ---------------------------------------------------------------------------
os.environ["TERM"] = "dumb"

# Export a convenient list of all providers for parametrization.
ALL_PROVIDERS = list(PROVIDER_DEFAULTS.keys())


@pytest.fixture
def runner():
    """Provide a fresh :class:`click.testing.CliRunner` for each test."""
    return CliRunner()


@pytest.fixture
def provider(request):
    """Indirect fixture that simply returns the provider name supplied by the param.

    Test modules use ``@pytest.mark.parametrize("provider", ALL_PROVIDERS, indirect=True)``
    and then request the ``provider`` fixture to obtain the string value.
    """
    return request.param


@pytest.fixture
def cli_cfg(provider):
    """Use the *real* ``clouds.yaml`` configuration for the test suite.

    Historically the CLI smoke‑tests created a temporary ``clouds.yaml`` file per
    provider.  The user has requested to stop using a temporary file so that the
    configuration persists across test runs.  This fixture therefore operates on
    the actual user configuration located at ``~/.config/cloudmesh/clouds.yaml``.

    The function makes sure the file contains the minimal keys required by the
    tests:

    * ``default_cloud`` is forced to the provider under test – this mirrors the
      behaviour of the original temporary‑file fixture which always set the
      default to the exercised provider.
    * Provider‑specific defaults from ``PROVIDER_DEFAULTS`` are merged with any
      existing user configuration for that provider.
    * A ``username`` entry is guaranteed to exist (fallback to ``smoke_test_user``).

    The fixture returns the absolute path to the (now‑real) ``clouds.yaml`` file.
    All subsequent ``run_cli`` calls will temporarily replace the global
    ``StateManager`` with a manager pointing at this same file, preserving the
    expected semantics of the original test suite.
    """

    # Resolve the real configuration file location.
    config_path = os.path.expanduser("~/.config/cloudmesh/clouds.yaml")

    # Load the existing configuration or start with an empty dict.
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
    except FileNotFoundError:
        cfg = {}
    except yaml.YAMLError:
        cfg = {}

    # Ensure required top‑level structures exist.
    cfg.setdefault("clouds", {})
    cfg.setdefault("username", "smoke_test_user")

    # Force the default cloud to the provider being exercised.
    cfg["default_cloud"] = provider

    # Populate ``cli2_reuse_vm`` with a known, existing VM if one is recorded in the
    # ``last_vm`` mapping for the active provider. For local providers like ``multipass``
    # the VM referenced in ``last_vm`` may have been deleted manually, causing the
    # subsequent key‑management test to fail when it attempts to ``multipass exec``
    # into a non‑existent instance. To make the test suite robust we verify that the
    # candidate actually exists; if it does not we fall back to the first running VM
    # reported by the provider's own ``list`` command.

    reuse_candidate = cfg.get("last_vm", {}).get(provider)
    valid_candidate = False
    if reuse_candidate:
        if provider == "multipass":
            try:
                out = subprocess.check_output(["multipass", "list", "--format", "json"], text=True)
                data = json.loads(out)
                existing_names = {vm.get("name") for vm in data.get("list", []) if vm.get("state") == "Running"}
                valid_candidate = reuse_candidate in existing_names
            except Exception:
                valid_candidate = False
        else:
            # For non‑local providers we assume the recorded name is still valid.
            valid_candidate = True
    if valid_candidate:
        cfg["cli2_reuse_vm"] = reuse_candidate
    else:
        # No valid reuse VM – try to discover any running VM for this provider.
        discovered = None
        if provider == "multipass":
            try:
                out = subprocess.check_output(["multipass", "list", "--format", "json"], text=True)
                data = json.loads(out)
                for vm in data.get("list", []):
                    if vm.get("state") == "Running":
                        discovered = vm.get("name")
                        break
            except Exception:
                discovered = None
        # Additional provider‑specific discovery could be added here.
        if discovered:
            cfg["cli2_reuse_vm"] = discovered
        else:
            cfg.pop("cli2_reuse_vm", None)

    # Merge provider defaults.
    defaults = PROVIDER_DEFAULTS[provider].copy()
    # Remove any internal ``has_*`` flags if present.
    defaults = {k: v for k, v in defaults.items() if not k.startswith("has_")}
    # Existing user overrides for this provider (if any).
    existing_provider_cfg = cfg["clouds"].get(provider, {})
    # Our merge order: start with defaults, then overlay user‑provided values.
    merged = defaults
    merged.update(existing_provider_cfg)
    cfg["clouds"][provider] = merged

    # Persist the updated configuration back to disk.
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f)

    # Return the absolute path – this matches the signature expected by the test
    # helpers (run_cli, etc.).
    return config_path


@pytest.fixture
def provider_info(provider):
    """Expose the full configuration dictionary for the given provider."""
    return PROVIDER_DEFAULTS[provider]


@pytest.fixture(autouse=True)
def debug_cli_test(request):
    """Automatically prints useful debugging information for each CLI test.

    The output includes the provider name (if the test uses the ``provider``
    fixture), the path to the temporary ``clouds.yaml`` configuration (``cli_cfg``),
    the internal ``StateManager`` config path, the ``last_vm`` value stored in the
    state manager for the current provider, and the VM name stored in
    ``shared_state`` (when available).

    This fixture is lightweight and does not interfere with test execution – it
    simply emits banners before each test runs, which aids troubleshooting when
    a test hangs or fails.
    """
    # Resolve optional fixtures safely – not all tests provide them.
    provider = request.getfixturevalue("provider") if "provider" in request.fixturenames else None
    cli_cfg = request.getfixturevalue("cli_cfg") if "cli_cfg" in request.fixturenames else None
    vm_name = shared_state.state.get("vm_name")

    # Simple prints for debugging – no Rich formatting.
    debug_info(
        request.node.name,
        provider=provider,
        cli_cfg=cli_cfg,
        vm_name=vm_name,
        state_path=state._manager.config_path,
        last_vm=state.get_last_vm(provider) if provider else None,
    )
