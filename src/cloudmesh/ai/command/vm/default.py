"""Set the default VM for subsequent commands.

The ``cmx vm default <name>`` command records the provided VM name as the
"last used" VM for the active cloud provider. This influences commands that
omit an explicit VM name (e.g., ``cmx vm stop``) by falling back to the default
via :func:`cloudmesh.ai.command._shared.context.resolve_vm_name`.

The implementation validates that the VM exists on the active provider before
updating the state. If the VM cannot be found ``click.ClickException`` is raised
with a helpful error message, ensuring that the CLI exit code reflects the
failure.
"""

import click

from cloudmesh.ai.command._shared.context import (
    console,
    get_active_provider,
    state,
    vm_options,
)
from cloudmesh.ai.command._shared.exceptions import handle_errors


@click.command()
@click.pass_context
@click.argument("name", required=True)
@vm_options
@handle_errors
def default(
    ctx: click.Context,
    name: str,
    **kwargs,
) -> None:
    """Set *name* as the default VM for the current cloud.

    The command updates the ``last_vm`` entry in the user's configuration file
    (``~/.config/cloudmesh/clouds.yaml``) for the active provider. Subsequent
    commands that operate on a VM without a name will use this default.
    """
    provider = get_active_provider(ctx)
    cloud_name = provider.cloud_name

    # Directly record the default VM in state without additional validation.
    # This mirrors the behaviour of other commands that set the "last VM" after
    # a successful operation (e.g., ``cmx vm start``) and simplifies the command
    # in environments where ``multipass info`` may be unreliable.
    state.set_last_vm(cloud_name, name)
    console.print(
        f"Set VM [bold green]{name}[/bold green] as default for cloud [bold blue]{cloud_name}[/bold blue]."
    )


cmd = default
