from unittest.mock import MagicMock, patch

import pytest

from cloudmesh.ai.vm.openstack.ChameleonManager import Provider


@pytest.fixture
def mock_config():
    return {
        "clouds": {
            "chameleon": {
                "site": "kvm@tacc",
                "project_name": "test-project",
                "auth_url": "https://api.tacc.chameleoncloud.org/v3",
                "username": "test-user",
                "password": "test-password",
                "domain_name": "Default",
            }
        }
    }


@pytest.fixture
def provider(mock_config):
    # We must patch all the references that ChameleonManager imports from chi
    # Using patch.start() to ensure the mocks are active during the Provider's lifecycle
    patchers = [
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi"),
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.server"),
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.lease"),
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.network"),
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.keypair"),
        patch("cloudmesh.ai.vm.openstack.ChameleonManager.authenticate_chi_from_cloud"),
    ]

    mocks = [p.start() for p in patchers]
    mock_chi = mocks[0]

    # Update the other mocks to refer to the main mock_chi's sub-mocks
    mocks[1].server = mock_chi.server
    mocks[2].lease = mock_chi.lease
    mocks[3].network = mock_chi.network
    mocks[4].keypair = mock_chi.keypair

    # Configure basic defaults for the mock_chi to avoid common attribute errors
    mock_chi.get.side_effect = lambda key: {
        "site": "kvm@tacc",
        "project_name": "test-project",
        "project_id": "proj-123",
        "user_id": "user-456",
        "allocation": "1000 SU",
    }.get(key)

    try:
        p = Provider(mock_config, cloud_name="chameleon")
        yield p
    finally:
        for p in reversed(patchers):
            p.stop()


def test_list_regions(provider):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as mock_chi:
        mock_chi.context.list_sites.return_value = {
            "kvm@tacc": {"description": "TACC KVM site", "status": "active"},
            "kvm@clemson": {"description": "Clemson KVM site", "status": "active"},
        }

        regions = provider.list_regions()

        assert isinstance(regions, list)
        assert len(regions) >= 1
        tacc_region = next((r for r in regions if r["name"] == "kvm@tacc"), None)
        assert tacc_region is not None
        assert tacc_region["description"] == "TACC KVM site"


def test_create_reservation_success(provider):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as mock_chi:
        mock_chi.lease.lease_duration.return_value = ("2026-10-06", "2026-10-07")
        # Mock the lease object returned by create_lease
        mock_lease = MagicMock()
        mock_lease.id = "lease-123"
        mock_chi.lease.create_lease.return_value = mock_lease

        result = provider.create_reservation(
            name="smoke-reservation", node_type="bare_metal", count=1, duration=1
        )

        assert result == "lease-123"


def test_create_reservation_no_project(provider):
    provider.config["clouds"]["chameleon"]["project_name"] = None

    result = provider.create_reservation(
        name="smoke-reservation", node_type="bare_metal", count=1
    )

    assert result is None


def test_get_account_info_success(provider):
    # The provider fixture already configures mock_chi.get
    info = provider.get_account_info()

    assert info["site"] == "kvm@tacc"
    assert info["project_name"] == "test-project"
    assert info["project_id"] == "proj-123"
    assert info["user_id"] == "user-456"
    assert info["allocation"] == "1000 SU"


# Chameleon deletion safety regressions.
# These tests use mocked cloud APIs and never access real VMs.


def test_delete_missing_target_never_deletes_other_vm(provider):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        other = MagicMock()
        other.name = "production-vm"
        other.id = "33333333-cccc-4ccc-8ccc-cccccccccccc"

        chi.server.list_servers.return_value = [other]
        chi.server.get_server.return_value = None

        with patch.object(provider, "release_floating_ip") as release:
            assert provider.delete("nonexistent-vm") is False

        chi.server.delete_server.assert_not_called()
        release.assert_not_called()


def test_delete_mismatched_lookup_uses_verified_target(provider):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        target = MagicMock()
        target.name = "vm-a"
        target.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        other = MagicMock()
        other.name = "other-vm"
        other.id = "99999999-eeee-4eee-8eee-eeeeeeeeeeee"

        chi.server.list_servers.return_value = [target, other]
        chi.server.get_server.return_value = other

        with patch.object(provider, "release_floating_ip"):
            assert provider.delete("vm-a") is True

        chi.server.delete_server.assert_called_once_with(target.id)


def test_delete_duplicate_exact_names_rejected(provider):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        first = MagicMock()
        first.name = "vm-dup"
        first.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        second = MagicMock()
        second.name = "vm-dup"
        second.id = "22222222-bbbb-4bbb-8bbb-bbbbbbbbbbbb"

        chi.server.list_servers.return_value = [first, second]
        chi.server.get_server.return_value = None

        with patch.object(provider, "release_floating_ip") as release:
            assert provider.delete("vm-dup") is False

        chi.server.delete_server.assert_not_called()
        release.assert_not_called()


@pytest.mark.parametrize(
    "identifier,expected",
    [
        ("11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa", True),
        ("11111111", True),
        ("abcd1234", False),
        ("1111", False),
    ],
)
def test_delete_id_matching_safety(provider, identifier, expected):
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        target = MagicMock()
        target.name = "vm-a"
        target.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        other = MagicMock()
        other.name = "vm-b"
        other.id = "abcd1234-bbbb-4bbb-8bbb-bbbbbbbbbbbb"

        duplicate_prefix = MagicMock()
        duplicate_prefix.name = "vm-c"
        duplicate_prefix.id = "abcd1234-cccc-4ccc-8ccc-cccccccccccc"

        chi.server.list_servers.return_value = [
            target, other, duplicate_prefix
        ]
        chi.server.get_server.return_value = None

        with patch.object(provider, "release_floating_ip") as release:
            assert provider.delete(identifier) is expected

        if expected:
            chi.server.delete_server.assert_called_once_with(target.id)
            release.assert_called_once()
        else:
            chi.server.delete_server.assert_not_called()
            release.assert_not_called()


def test_delete_never_detaches_fip_from_unrelated_server(provider):
    """Deletion must not detach a floating IP from a different VM."""
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        target = MagicMock()
        target.name = "vm-a"
        target.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        unrelated = MagicMock()
        unrelated.name = "production-vm"
        unrelated.id = "99999999-eeee-4eee-8eee-eeeeeeeeeeee"

        chi.server.list_servers.return_value = [target, unrelated]

        # Simulate the lookup returning the wrong server.
        chi.server.get_server.return_value = unrelated

        with patch.object(
            provider, "_get_floating_ip", return_value="203.0.113.10"
        ):
            result = provider.delete("vm-a")

        assert result is True
        chi.server.delete_server.assert_called_once_with(target.id)

        # The unrelated VM must never lose its floating IP.
        unrelated.detach_floating_ip.assert_not_called()


def test_delete_releases_fip_from_verified_server(provider):
    """The verified target receives floating-IP cleanup without re-lookup."""
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        target = MagicMock()
        target.name = "vm-a"
        target.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

        chi.server.list_servers.return_value = [target]
        chi.server.get_server.side_effect = AssertionError(
            "Unexpected second server lookup"
        )

        with patch.object(
            provider, "_get_floating_ip", return_value="203.0.113.10"
        ):
            assert provider.delete("vm-a") is True

        chi.server.get_server.assert_not_called()
        target.detach_floating_ip.assert_called_once_with(
            "203.0.113.10", delete=True
        )
        chi.server.delete_server.assert_called_once_with(target.id)


def test_delete_fip_address_belongs_to_verified_server(provider):
    """Delete must use the verified VM's floating IP, not another VM's."""
    with patch("cloudmesh.ai.vm.openstack.ChameleonManager.chi") as chi:
        target = MagicMock()
        target.name = "vm-a"
        target.id = "11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        target.addresses = {
            "public": [
                {
                    "OS-EXT-IPS:type": "floating",
                    "addr": "203.0.113.10",
                }
            ]
        }

        unrelated = MagicMock()
        unrelated.name = "production-vm"
        unrelated.id = "99999999-eeee-4eee-8eee-eeeeeeeeeeee"
        unrelated.addresses = {
            "public": [
                {
                    "OS-EXT-IPS:type": "floating",
                    "addr": "203.0.113.20",
                }
            ]
        }

        chi.server.list_servers.return_value = [target, unrelated]
        chi.server.get_server.return_value = unrelated

        assert provider.delete("vm-a") is True

        target.detach_floating_ip.assert_called_once_with(
            "203.0.113.10", delete=True
        )
        unrelated.detach_floating_ip.assert_not_called()
        chi.server.get_server.assert_not_called()
        chi.server.delete_server.assert_called_once_with(target.id)
