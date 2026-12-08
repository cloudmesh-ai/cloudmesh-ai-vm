"""Tests for the Libcloud key‑pair API implementation.

These tests exercise the ``AwsProvider`` (as a representative concrete
implementation of :class:`LibcloudManager`) and verify that the generic
key‑management methods (`get_keys`, `upload_key`, `delete_key`) correctly
delegate to libcloud's ``list_key_pairs``, ``import_key_pair_from_file``,
``get_key_pair`` and ``delete_key_pair`` APIs. They also confirm that providers
without key‑pair support raise :class:`ProviderFeatureNotSupported`.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from cloudmesh.ai.vm.aws.AwsManager import Provider as AwsProvider
from cloudmesh.ai.vm.azure.AzureManager import Provider as AzureProvider
from cloudmesh.ai.vm.google.GoogleManager import Provider as GoogleProvider
from cloudmesh.ai.vm.exceptions import ProviderFeatureNotSupported

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _key_name() -> str:
    """Return a deterministic key name for tests."""
    return "test-key"


def _fingerprint(name: str) -> str:
    """Derive a deterministic fingerprint from a key name.

    The exact value is not important; it only needs to be stable for the test
    assertions.
    """
    return f"fp-{name}"


def _key_pair(name: str, fingerprint: str | None = None) -> MagicMock:
    """Create a minimal mock object that mimics a libcloud ``KeyPair``.

    The object provides ``name`` and optionally ``fingerprint`` attributes.
    """
    kp = MagicMock()
    kp.name = name
    if fingerprint is not None:
        kp.fingerprint = fingerprint
    return kp


def _unsupported_driver() -> object:
    """Return an object that raises ``NotImplementedError`` for any attribute.

    Used to simulate providers (e.g., Azure, Google) that do not implement the
    libcloud key‑pair API.
    """

    class Dummy:
        def __getattr__(self, item):  # pragma: no cover
            raise NotImplementedError()

    return Dummy()


# Minimal configuration used by the AWS, Azure, and Google providers.
CONFIG = {
    "clouds": {
        "aws": {
            "access_key": "test-access",
            "secret_key": "test-secret",  # pragma: allowlist secret
            "region": "us-east-1",
        },
        "azure": {
            "tenant_id": "test-tenant",
            "subscription_id": "test-sub",
            "client_id": "test-client",
            "client_secret": "test-secret",  # pragma: allowlist secret
        },
        "google": {
            "project_id": "test-project",
            "service_account_email": "test@example.iam.gserviceaccount.com",
            "private_key": "/path/to/key.json",
        },
    }
}


@pytest.fixture
def aws() -> AwsProvider:
    """Create an ``AwsProvider`` instance with a mocked driver.

    The ``AwsProvider`` normally creates its driver via ``get_driver``. We patch
    that method to return a simple ``MagicMock`` so that the provider can be
    instantiated without real AWS credentials.
    """
    driver = MagicMock()
    # ``AwsManager.get_driver`` is a classmethod on the manager class.
    with patch(
        "cloudmesh.ai.vm.aws.AwsManager.get_driver",
        return_value=MagicMock(return_value=driver),
    ):
        provider = AwsProvider(CONFIG)
    # Ensure the provider uses the mocked driver.
    provider.driver = driver
    return provider


def test_get_keys_lists_key_pairs(aws: AwsProvider):
    names = [_key_name(), _key_name() + "-2"]
    aws.driver.list_key_pairs.return_value = [_key_pair(name, _fingerprint(name)) for name in names]

    assert aws.get_keys() == [{"name": name, "fingerprint": _fingerprint(name)} for name in names]


def test_get_keys_without_fingerprint(aws: AwsProvider):
    name = _key_name()
    # ``fingerprint`` attribute omitted on purpose.
    aws.driver.list_key_pairs.return_value = [_key_pair(name)]

    assert aws.get_keys() == [{"name": name, "fingerprint": "N/A"}]


def test_get_keys_error_returns_empty_list(aws: AwsProvider):
    aws.driver.list_key_pairs.side_effect = Exception("request failed")
    assert aws.get_keys() == []


def test_upload_key_imports_the_public_key_file(aws: AwsProvider, tmp_path: Path, monkeypatch):
    # Simulate a user's ``~/.ssh`` directory with a public key file.
    monkeypatch.setenv("HOME", str(tmp_path))
    ssh_dir = tmp_path / ".ssh"
    ssh_dir.mkdir()
    pub_key = ssh_dir / "id_ed25519.pub"
    pub_key.write_text("ssh-ed25519 AAAA test\n")
    name = _key_name()

    assert aws.upload_key("~/.ssh/id_ed25519.pub", name) is True
    aws.driver.import_key_pair_from_file.assert_called_once_with(name, str(pub_key))


def test_upload_key_error_returns_false(aws: AwsProvider, tmp_path: Path):
    # Create a simple public key file without using ``~`` expansion.
    pub_key = tmp_path / "id_ed25519.pub"
    pub_key.write_text("ssh-ed25519 AAAA test\n")
    aws.driver.import_key_pair_from_file.side_effect = Exception("duplicate key")

    assert aws.upload_key(str(pub_key), _key_name()) is False


def test_delete_key_deletes_the_named_key_pair(aws: AwsProvider):
    name = _key_name()
    pair = _key_pair(name, _fingerprint(name))
    aws.driver.get_key_pair.return_value = pair
    aws.driver.delete_key_pair.return_value = True

    assert aws.delete_key(name) is True
    aws.driver.get_key_pair.assert_called_once_with(name)
    aws.driver.delete_key_pair.assert_called_once_with(pair)


def test_delete_unknown_key_returns_false(aws: AwsProvider):
    aws.driver.get_key_pair.side_effect = Exception("key pair does not exist")
    assert aws.delete_key(_key_name()) is False
    # ``delete_key_pair`` should never be called when lookup fails.
    aws.driver.delete_key_pair.assert_not_called()


@pytest.mark.parametrize(
    "provider_class, driver_path",
    [
        (AzureProvider, "cloudmesh.ai.vm.azure.AzureManager.AzureDriver"),
        (GoogleProvider, "cloudmesh.ai.vm.google.GoogleManager.GCEDriver"),
    ],
    ids=["azure", "google"],
)
def test_driver_without_key_pairs_is_not_supported(provider_class, driver_path, tmp_path: Path):
    # Patch the driver constructor to return an object that raises
    # ``NotImplementedError`` for any attempted key‑pair interaction.
    with patch(driver_path, return_value=_unsupported_driver()):
        provider = provider_class(CONFIG)
    public_key = tmp_path / "id_ed25519.pub"
    public_key.write_text("ssh-ed25519 AAAA test\n")

    # All three operations should raise ``ProviderFeatureNotSupported``.
    with pytest.raises(ProviderFeatureNotSupported):
        provider.get_keys()
    with pytest.raises(ProviderFeatureNotSupported):
        provider.upload_key(str(public_key), _key_name())
    with pytest.raises(ProviderFeatureNotSupported):
        provider.delete_key(_key_name())


def test_cli_key_delete_failure_reports_the_error(tmp_path: Path):
    """``cmx vm key delete`` should report the provider‑level failure.

    The CLI implementation catches the boolean ``False`` return value from
    ``delete_key`` and prints a human‑readable error. Previously a ``NameError``
    leaked, which this test guards against.
    """
    from click.testing import CliRunner
    from cloudmesh.ai.command.vm import cmx

    name = _key_name()
    provider = MagicMock()
    provider.delete_key.return_value = False

    with patch(
        "cloudmesh.ai.command.key.delete.get_active_provider",
        return_value=provider,
    ):
        result = CliRunner().invoke(cmx, ["vm", "key", "delete", name])

    provider.delete_key.assert_called_once_with(name)
    assert f"Failed to delete key {name}" in result.output
    assert "Unexpected Error" not in result.output
