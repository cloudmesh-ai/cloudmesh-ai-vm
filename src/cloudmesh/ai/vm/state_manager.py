from typing import Any

# ---------------------------------------------------------------------------
# We assume the `yamldb` package is installed in the environment.
# Directly import the `YamlDB` class. If the import fails, the exception will
# propagate, surfacing a clear error that the required dependency is missing.
# ---------------------------------------------------------------------------
from yamldb import YamlDB


class StateManager:
    """Handles persistent state for cloudmesh‑ai‑vm using yamldb.
    Provides dynamic access to the YAML configuration.
    """

    def __init__(self, config_path: str):
        self.config_path = config_path
        # ``YamlDB`` provides a simple key‑value store backed by a YAML file.
        self.db = YamlDB(filename=config_path)

    def get_cloud_config(self, cloud_name: str) -> dict[str, Any]:
        """Retrieves configuration for a specific cloud.

        Returns a dictionary to maintain backward compatibility with providers.
        """
        config = self.db.get(f"clouds.{cloud_name}")
        return config if isinstance(config, dict) else {}

    def increment_counter(self) -> int:
        """Increments the global VM counter and saves it."""
        counter = self.db.get("counter", 0) or 0
        new_counter = counter + 1
        self.db.set("counter", new_counter)
        return new_counter

    def set_last_vm(self, cloud_name: str, vm_name: str):
        """Sets the last used VM for a specific cloud."""
        self.db.set(f"last_vm.{cloud_name}", vm_name)

    def get_last_vm(self, cloud_name: str) -> str | None:
        """Returns the last used VM name for ``cloud_name``.

        The previous implementation attempted to filter out names that did not
        contain the cloud identifier, which unintentionally discarded legitimate
        VM names that follow the default naming scheme (e.g. ``{username}-{counter}``).
        The ``StateManager`` now returns the stored value whenever it is a string.
        Callers (e.g. ``resolve_vm_name``) already verify existence via
        ``provider.info`` and will fall back if the VM is stale.
        """
        vm_name = self.db.get(f"last_vm.{cloud_name}")
        if isinstance(vm_name, str):
            return vm_name
        return None

    @property
    def config(self):
        """Returns ``self`` to act as the config object.

        This allows ``state.config.get_cloud_config(...)`` to continue working.
        """
        return self
