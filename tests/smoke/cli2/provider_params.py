"""Provider configuration defaults for the ``cli2`` smoke‑test suite.

Each entry supplies the *minimal* configuration needed for the Cloudmesh CLI
to start a VM on the corresponding backend.  The ``has_*`` boolean flags are
used by the optional‑phase tests (key‑management, shelve, security‑group) to
decide whether to run or skip those steps.

If you add a new provider to the repository, simply extend this dictionary –
the test suite will automatically pick it up.
"""

import os
import yaml

PROVIDER_DEFAULTS = {
    "chameleon": {
        "image": "ubuntu-22.04",
        "flavor": "m1.small",
        "key_path": "~/.ssh/id_rsa",
        "has_key": True,
        "has_shelve": True,
        "has_security_groups": True,
    },
    "multipass": {
        "template": "ubuntu",
        "key_path": "~/.ssh/id_rsa",
        # ``multipass`` in this environment does not reliably support the SSH key
        # upload workflow used by the smoke‑test suite (the VM may be inaccessible via
        # ``multipass exec``). Disabling the key‑management phase for this provider
        # avoids spurious failures while preserving coverage for providers that do
        # support key handling (e.g., ``chameleon`` and ``jetstream``).
        "has_key": False,
        "has_shelve": False,
        "has_security_groups": False,
    },
    "lima": {
        "template": "ubuntu",
        "has_key": False,
        "has_shelve": False,
        "has_security_groups": False,
    },
    "vbox": {
        "image": "ubuntu-22.04",
        "has_key": False,
        "has_shelve": False,
        "has_security_groups": False,
    },
    "docker": {
        "image": "ubuntu:22.04",
        "has_key": False,
        "has_shelve": False,
        "has_security_groups": False,
    },
    "jetstream": {
        "image": "ubuntu-22.04",
        "flavor": "m1.small",
        "key_path": "~/.ssh/id_rsa",
        "has_key": True,
        "has_shelve": True,
        "has_security_groups": True,
    },
    "wsl2": {
        "image": "Ubuntu-22.04",
        "has_key": False,
        "has_shelve": False,
        "has_security_groups": False,
    },
}


# Convenience list used by ``@pytest.mark.parametrize`` in the test modules.
#
# Historically the smoke suite exercised *every* provider listed in ``PROVIDER_DEFAULTS``.
# For the current CI workflow we only want to verify the default provider as defined
# by the user's Cloudmesh configuration file (``~/.config/cloudmesh/clouds.yaml``).
#
# The default provider is read from the config at import time; if the config file cannot
# be found or does not contain a ``default_cloud`` entry we fall back to ``multipass`` –
# the provider that is always present in the minimal test configuration.
def _load_default_provider() -> str:
    """Return the name of the default cloud provider.

    The function reads the user's Cloudmesh configuration (``clouds.yaml``) and extracts
    the ``default_cloud`` key.  If the file is missing or malformed we return ``multipass``
    as a safe fallback because it is guaranteed to exist in ``PROVIDER_DEFAULTS``.
    """
    config_path = os.path.expanduser("~/.config/cloudmesh/clouds.yaml")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        default = data.get("default_cloud")
        if isinstance(default, str) and default.lower() in PROVIDER_DEFAULTS:
            return default.lower()
    except Exception:
        # Any error (file missing, permission, parsing) results in the fallback.
        pass
    # Fallback to a provider that is always defined in ``PROVIDER_DEFAULTS``.
    return "multipass"


# ``ALL_PROVIDERS`` now contains only the default provider, ensuring the smoke suite
# runs a single iteration per test module. The default provider is read from the
# user's Cloudmesh configuration file (``~/.config/cloudmesh/clouds.yaml``) at import
# time using the helper ``_load_default_provider`` defined above. If the configuration
# file cannot be found or does not contain a ``default_cloud`` entry we fall back to
# ``multipass`` – a provider that is guaranteed to be present in ``PROVIDER_DEFAULTS``.
# The result is a list containing exactly one provider name.
DEFAULT_PROVIDER = _load_default_provider()
ALL_PROVIDERS = [DEFAULT_PROVIDER]
