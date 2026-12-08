import click

from cloudmesh.ai.command._shared.context import (
    console,
    get_active_provider,
    vm_options,
)
from cloudmesh.ai.command._shared.exceptions import handle_errors


@click.command()
@click.argument("name", required=False)
@click.pass_context
@vm_options
@handle_errors
def ssh_config(ctx: click.Context, name: str | None = None, **kwargs):
    """Generate SSH configuration for the VM.

    * ``name`` – optional VM name.  If supplied it is passed to the provider's
      ``get_ssh_config`` method **only if** that method accepts a ``name``
      argument.  When omitted, the provider is called without arguments.

    The command prints the configuration on success or a friendly
    ``"Could not generate SSH config."`` message when a config cannot be
    produced.  Errors are indicated by a ``None`` return value or by a string
    that starts with ``"Error:"`` – in both cases we treat the situation as a
    non‑error for the CLI (exit status ``0``) to preserve historic behaviour.
    """
    provider = get_active_provider(ctx)
    config = None

    # Only attempt to call the method if it exists on the provider.
    if hasattr(provider, "get_ssh_config"):
        get_cfg = provider.get_ssh_config
        try:
            # First try to pass the name if one was given.
            if name:
                config = get_cfg(name)  # type: ignore[arg-type]
            else:
                config = get_cfg()
        except TypeError:
            # Provider does not accept a ``name`` argument – call without it.
            config = get_cfg()
        # Normalise error strings – treat any string beginning with "Error:" as a failure.
        if isinstance(config, str) and config.startswith("Error:"):
            config = None

    if config:
        console.print(config)
    else:
        console.print("Could not generate SSH config.")


cmd = ssh_config
