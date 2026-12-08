import sys
import traceback

from cloudmesh.ai.common.stopwatch import StopWatch
from rich.console import Console
from rich.text import Text

from cloudmesh.ai.command.vm._shared.context import state
from cloudmesh.ai.vm.state_manager import StateManager
import yaml


def print_header(msg):
    print()
    Console().print(f"\n[bold blue]=== {msg} ===[/bold blue]\n")


def print_debug_info(msg, result):
    print(f"DEBUG: {msg}")
    converted_output = Text(result.output, style="blue")
    print(converted_output)
    print("DEBUG: Exit code:", result.exit_code)
    if result.exception:
        print("DEBUG: Exception:", result.exception)
        print("DEBUG: Exception traceback:")
        traceback.print_exception(
            type(result.exception),
            result.exception,
            result.exception.__traceback__,
            file=sys.stdout,
        )


class CliStep:
    def __init__(self, msg, timer_name=None):
        self.msg = msg
        self.timer_name = timer_name
        self.timer_ctx = None
        self.result = None
        self._debug_called = False

    def __enter__(self):
        # 1. Timing
        if self.timer_name:
            StopWatch.start(self.timer_name)

        # 2. Header
        print_header(self.msg)
        return self

    def debug(self, msg, result):
        """Explicitly print debug info and mark this step as having debugged."""
        self.result = result
        self._debug_called = True
        print_debug_info(msg, result)

    def __exit__(self, exc_type, exc_val, exc_tb):
        # 1. Automatic debug on CLI failure (non-zero exit code)
        if self.result and self.result.exit_code != 0 and not self._debug_called:
            print_debug_info(f"Step '{self.msg}' failed automatically", self.result)

        # 2. Automatic traceback on Python exception
        if exc_type and "Skip" not in exc_type.__name__:
            Console().print(f"\\n[bold red]Exception in step '{self.msg}':[/bold red]")
            traceback.print_exception(exc_type, exc_val, exc_tb, file=sys.stdout)

        # 3. Exit timing context
        if self.timer_name:
            StopWatch.stop(self.timer_name)
            value = StopWatch.get(self.timer_name)
            Console().print(f"[bold green]Step '{self.msg}' completed in {value:.2f} seconds[/bold green]\n")


def cli_step(msg, timer_name=None):
    """Context manager for CLI test steps."""
    return CliStep(msg, timer_name)


def setup_cli_config(tmp_path, provider_name, config_data):
    """
    Sets up a temporary config file and injects it into the CLI's state proxy.
    """
    config_dir = tmp_path / ".config" / "cloudmesh"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "clouds.yaml"

    # Merge provider config into the base config
    # The temporary configuration must contain a ``default_cloud`` entry so that the
    # CLI's ``vm_group`` bootstrap logic correctly sets ``OS_CLOUD``.  Without this
    # the ``vm start`` command falls back to the historic ``multipass`` default,
    # causing failures for providers such as ``wsl2`` that are not present in the
    # temporary config.  We therefore include ``default_cloud`` pointing at the
    # provider being exercised.
    # ``wsl2`` requires a ``rootfs`` entry in the clouds.yaml configuration. The
    # generic ``provider_params`` dictionary defines an ``image`` key for most
    # providers (e.g., Multipass).  For WSL2 we translate ``image`` → ``rootfs`` so
    # the temporary config satisfies the provider's validation logic.
    if provider_name == "wsl2" and isinstance(config_data, dict) and "image" in config_data:
        # Copy to avoid mutating the original fixture data.
        config_data = dict(config_data)
        config_data["rootfs"] = config_data.pop("image")

    full_config = {
        "username": "smoke_test_user",
        "default_cloud": provider_name,
        "clouds": {provider_name: config_data},
    }

    with open(config_file, "w") as f:
        yaml.dump(full_config, f)

    # Inject a new StateManager instance into the global state proxy
    new_manager = StateManager(str(config_file))
    state.set_manager(new_manager)

    return str(config_file)


# ---------------------------------------------------------------------------
# Helper functions for persisting the reusable VM name in the temporary clouds.yaml
# ---------------------------------------------------------------------------


def read_cli2_reuse_vm(config_path: str) -> str | None:
    """Return the value of the ``cli2_reuse_vm`` key from a temporary clouds.yaml.

    The smoke‑test suite creates a temporary ``clouds.yaml`` for each provider.
    By storing the name of a VM that has already been started we can reuse that
    VM in subsequent test runs without needing an external environment variable.
    If the key is missing, the function returns ``None``.
    """
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        # The reusable name is stored at the top level of the file (outside the
        # ``clouds`` mapping) to keep it independent of provider‑specific schema.
        return data.get("cli2_reuse_vm")
    except Exception:
        # Any error (file missing, parse problem) is treated as "no reuse".
        return None


def write_cli2_reuse_vm(config_path: str, vm_name: str) -> None:
    """Write/overwrite the ``cli2_reuse_vm`` key in a temporary clouds.yaml.

    The function loads the existing configuration, updates (or creates) the
    ``cli2_reuse_vm`` entry, and writes the YAML back to disk. Errors are ignored
    because the reuse feature is optional – a failure to persist should not cause
    the test suite to abort.
    """
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        data["cli2_reuse_vm"] = vm_name
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f)
    except Exception:
        # Silently ignore any persistence problems; the suite will simply fall
        # back to creating a fresh VM on the next run.
        pass
