"""Utility helpers for consistent debugging output across CLI smoke tests.

The original test suite printed a mixture of ``banner`` (rich styled) and plain
``print`` statements.  To make the output uniform and easier to grep, this module
provides two small functions:

* ``debug_info`` – prints a standard header with information about the test
  execution context (test name, provider, configuration paths, last VM, etc.).
* ``print_cli_command`` – prints the exact command that will be passed to the
  ``click`` ``CliRunner``.  All tests that invoke ``run_cli`` will now call this
  helper, ensuring the command appears in the log consistently.

Both functions use plain ``print`` so the output is simple text (no Rich banner
formatting) – this matches the user's request for non‑styled debugging output.
"""

from __future__ import annotations

from typing import Optional


def debug_info(
    test_name: str,
    *,
    provider: Optional[str] = None,
    cli_cfg: Optional[str] = None,
    vm_name: Optional[str] = None,
    state_path: Optional[str] = None,
    last_vm: Optional[str] = None,
) -> None:
    """Print a uniform debugging block for a test.

    Parameters
    ----------
    test_name:
        Name of the pytest test (``request.node.name``).
    provider:
        Provider string, when the ``provider`` fixture is present.
    cli_cfg:
        Path to the temporary ``clouds.yaml`` used for the test.
    vm_name:
        The VM name stored in ``shared_state`` (if any).
    state_path:
        Path to the ``StateManager`` configuration file – typically the user's
        ``~/.config/cloudmesh/clouds.yaml``.
    last_vm:
        The last VM name recorded in the state manager for the current provider.
    """
    print(f"--- Debug Info for test: {test_name} ---")
    if provider:
        print(f"Provider: {provider}")
    if cli_cfg:
        print(f"cli_cfg path: {cli_cfg}")
    if state_path:
        print(f"StateManager config path: {state_path}")
    if last_vm:
        print(f"Last VM for provider: {last_vm}")
    if vm_name:
        print(f"Current vm_name in shared_state: {vm_name}")


def print_cli_command(*parts: str) -> None:
    """Print the exact CLI command that will be executed.

    The ``run_cli`` helper and individual tests construct the command as a list of
    strings.  Passing those parts to this function prints a single line that mimics
    what a user would type, e.g. ``cmx vm run my-vm hostname``.
    """
    if parts:
        cmd = " ".join(parts)
        print(f"Invoking CLI command: {cmd}")
