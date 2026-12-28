from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import AzureError, ResourceNotFoundError
from databricks.sdk.service import catalog, iam, sql

from agent.setup_databricks import SECRET_NAME, SetupConfig, setup


@pytest.fixture
def context():
    account = MagicMock()
    workspace = MagicMock()
    vault = MagicMock()
    config = SetupConfig(
        workspace_id=123,
        warehouse_id="warehouse-1",
        principal_name="databricks-platform-intelligence-123",
        principal_id=None,
        secret_days=90,
        rotate_secret=False,
    )
    principal = SimpleNamespace(
        id="42",
        application_id="00000000-0000-0000-0000-000000000123",
        display_name=config.principal_name,
        active=True,
        roles=[],
    )
    workspace.api_client.do.return_value = {"X-Databricks-Org-Id": "123"}
    account.service_principals.list.return_value = []
    account.service_principals.create.return_value = principal
    account.service_principals.get.return_value = principal
    account.workspace_assignment.list.return_value = []
    account.service_principal_secrets.create.return_value = SimpleNamespace(
        id="secret-id", secret="test-secret-value"
    )
    vault.get_secret.side_effect = ResourceNotFoundError("missing")
    vault.set_secret.return_value.properties.version = "key-vault-version"
    return account, workspace, vault, config, principal


def test_new_setup_creates_identity_grants_and_stores_secret(context, capsys):
    account, workspace, vault, config, principal = context

    principal_id, client_id, version = setup(account, workspace, vault, config)

    assert (principal_id, client_id, version) == (
        "42", principal.application_id, "key-vault-version"
    )
    account.workspace_assignment.update.assert_called_once_with(
        123, 42, permissions=[iam.WorkspacePermission.USER]
    )
    calls = workspace.grants.update.call_args_list
    assert [(call.args[0], call.args[1]) for call in calls] == [
        ("catalog", "system"),
        ("schema", "system.ai"),
        ("schema", "system.compute"),
        ("schema", "system.lakeflow"),
        ("schema", "system.query"),
        ("mcp_service", "system.ai.genie_one_mcp"),
    ]
    assert calls[-1].kwargs["changes"][0].add == [catalog.Privilege.EXECUTE]
    warehouse_acl = workspace.warehouses.update_permissions.call_args.kwargs["access_control_list"][0]
    assert warehouse_acl.service_principal_name == principal.application_id
    assert warehouse_acl.permission_level == sql.WarehousePermissionLevel.CAN_USE
    account.service_principal_secrets.create.assert_called_once_with(
        "42", lifetime=f"{90 * 86400}s", scopes=["ai-gateway"]
    )
    vault.set_secret.assert_called_once_with(
        SECRET_NAME,
        "test-secret-value",
        tags={
            "databricks-principal-id": "42",
            "databricks-client-id": principal.application_id,
            "databricks-workspace-id": "123",
        },
    )
    assert "test-secret-value" not in capsys.readouterr().out


def test_wrong_workspace_fails_before_changes(context):
    account, workspace, vault, config, _ = context
    workspace.api_client.do.return_value = {"X-Databricks-Org-Id": "456"}
    with pytest.raises(ValueError, match="workspace host and workspace ID"):
        setup(account, workspace, vault, config)
    account.service_principals.create.assert_not_called()
    workspace.grants.update.assert_not_called()
    vault.set_secret.assert_not_called()


def test_existing_untagged_secret_is_not_overwritten(context):
    account, workspace, vault, config, _ = context
    vault.get_secret.side_effect = None
    vault.get_secret.return_value.properties = SimpleNamespace(
        enabled=True, tags={}, version="existing"
    )
    with pytest.raises(ValueError, match="different integration"):
        setup(account, workspace, vault, replace(config, principal_id="42"))
    workspace.grants.update.assert_not_called()
    vault.set_secret.assert_not_called()


def test_resume_preserves_existing_secret_and_assignment(context):
    account, workspace, vault, config, principal = context
    vault.get_secret.side_effect = None
    vault.get_secret.return_value.properties = SimpleNamespace(
        enabled=True,
        version="existing-version",
        tags={
            "databricks-principal-id": "42",
            "databricks-client-id": principal.application_id,
            "databricks-workspace-id": "123",
        },
    )
    account.workspace_assignment.list.return_value = [
        SimpleNamespace(
            principal=SimpleNamespace(principal_id=42),
            permissions=[iam.WorkspacePermission.USER],
        )
    ]
    assert setup(account, workspace, vault, replace(config, principal_id="42"))[2] == "existing-version"
    account.workspace_assignment.update.assert_not_called()
    account.service_principal_secrets.create.assert_not_called()
    vault.set_secret.assert_not_called()


def test_existing_workspace_admin_is_not_modified(context):
    account, workspace, vault, config, _ = context
    account.workspace_assignment.list.return_value = [
        SimpleNamespace(
            principal=SimpleNamespace(principal_id=42),
            permissions=[iam.WorkspacePermission.ADMIN],
        )
    ]
    with pytest.raises(ValueError, match="administrator"):
        setup(account, workspace, vault, replace(config, principal_id="42"))
    account.workspace_assignment.update.assert_not_called()
    workspace.grants.update.assert_not_called()


def test_unknown_workspace_assignment_is_not_silently_accepted(context):
    account, workspace, vault, config, _ = context
    account.workspace_assignment.list.return_value = [
        SimpleNamespace(principal=SimpleNamespace(principal_id=42), permissions=[])
    ]
    with pytest.raises(ValueError, match="does not grant USER"):
        setup(account, workspace, vault, replace(config, principal_id="42"))
    account.workspace_assignment.update.assert_not_called()
    workspace.grants.update.assert_not_called()


def test_rotation_creates_new_secret_version(context):
    account, workspace, vault, config, principal = context
    vault.get_secret.side_effect = None
    vault.get_secret.return_value.properties = SimpleNamespace(
        enabled=True,
        version="old-version",
        tags={
            "databricks-principal-id": "42",
            "databricks-client-id": principal.application_id,
            "databricks-workspace-id": "123",
        },
    )
    assert setup(
        account, workspace, vault, replace(config, principal_id="42", rotate_secret=True)
    )[2] == "key-vault-version"
    account.service_principal_secrets.create.assert_called_once()
    vault.set_secret.assert_called_once()


def test_key_vault_failure_does_not_expose_secret(context, capsys):
    account, workspace, vault, config, _ = context
    vault.set_secret.side_effect = AzureError("test-secret-value")
    with pytest.raises(RuntimeError, match="secret-id") as error:
        setup(account, workspace, vault, config)
    assert "test-secret-value" not in str(error.value)
    assert "test-secret-value" not in capsys.readouterr().out
