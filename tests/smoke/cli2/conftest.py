"""Common fixtures for the ``cli2`` smoke‑test suite.

The fixtures defined here are used by every phase file.  ``runner`` provides a
``CliRunner`` instance, and ``cli_cfg`` creates a temporary ``clouds.yaml`` that
contains only the minimal configuration for the provider being exercised.
"""

import os
import pytest
import yaml
from click.testing import CliRunner

from .cli_step_helper import setup_cli_config
from .provider_params import PROVIDER_DEFAULTS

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
def cli_cfg(tmp_path_factory, provider):
    """Create a temporary ``clouds.yaml`` for the given ``provider``.

    The fixture now merges the real user configuration (``~/.config/cloudmesh/clouds.yaml``)
    into the minimal provider defaults. This ensures that the smoke tests exercise
    the actual image, flavor, key‑path, and username values that a user would have in
    their environment, rather than the hard‑coded placeholders defined in
    ``PROVIDER_DEFAULTS``.

    The function also removes any internal ``has_*`` flags before writing the yaml
    file. The session scope ensures the temporary config persists across all phase
    tests for a particular provider.
    """
    # Start with the minimal defaults for the provider.
    cfg = PROVIDER_DEFAULTS[provider].copy()

    # Load the real Cloudmesh configuration if it exists. Errors (missing file or
    # malformed YAML) are ignored – we simply fall back to the defaults.
    config_path = os.path.expanduser("~/.config/cloudmesh/clouds.yaml")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            actual_config = yaml.safe_load(f) or {}
    except (FileNotFoundError, yaml.YAMLError):
        actual_config = {}

    # Merge provider‑specific overrides from the user's config.
    cfg.update(actual_config.get("clouds", {}).get(provider, {}))
    # Ensure a username key exists; fall back to a generic placeholder if not set.
    cfg.setdefault("username", actual_config.get("username", "smoke_test_user"))

    # Remove the internal ``has_*`` flags – they are not part of the Cloudmesh config.
    yaml_cfg = {k: v for k, v in cfg.items() if not k.startswith("has_")}
    temp_dir = tmp_path_factory.mktemp(f"cli2_{provider}")
    return setup_cli_config(temp_dir, provider, yaml_cfg)


@pytest.fixture
def provider_info(provider):
    """Expose the full configuration dictionary for the given provider."""
    return PROVIDER_DEFAULTS[provider]
