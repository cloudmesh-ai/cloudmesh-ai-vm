import click

from cloudmesh.ai.command._shared.context import console, get_active_provider
from cloudmesh.ai.command._shared.exceptions import handle_errors, VMCommandError


@click.command()
@click.pass_context
@click.argument("key_name")
@handle_errors
def delete_key(ctx: click.Context, key_name: str):
    """Delete an SSH key from the cloud provider."""
    provider = get_active_provider(ctx)
    # Determine whether the provider requires a VM name for key deletion.
    vm_name: str | None = None
    if provider.cloud_name in ("multipass", "lima"):
        from cloudmesh.ai.command._shared.context import resolve_vm_name

        vm_name = resolve_vm_name(ctx, None)

    # Call the appropriate delete_key signature.
    if vm_name:
        success = provider.delete_key(key_name, vm_name)
    else:
        success = provider.delete_key(key_name)
    if success:
        console.print(f"Successfully deleted key [bold green]{key_name}[/bold green].")
    else:
        raise VMCommandError(f"Failed to delete key {key_name}.")


cmd = delete_key
