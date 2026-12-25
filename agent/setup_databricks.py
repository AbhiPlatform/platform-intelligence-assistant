"""Provision a dedicated Databricks identity and store its OAuth secret in Key Vault."""

import argparse
import logging
import re
from dataclasses import dataclass
from uuid import UUID

from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.identity import AzureCliCredential
from azure.keyvault.secrets import SecretClient
from databricks.sdk import AccountClient, WorkspaceClient
from databricks.sdk.service import catalog, iam, sql

from agent.agent import validate_workspace

SECRET_NAME = "databricks-client-secret"


@dataclass(frozen=True)
class SetupConfig:
    workspace_id: int
    warehouse_id: str
    principal_name: str
    principal_id: str | None
    secret_days: int
    rotate_secret: bool


def existing_secret_properties(vault: SecretClient):
    try:
        return vault.get_secret(SECRET_NAME).properties
    except ResourceNotFoundError:
        return None


def setup(account: AccountClient, workspace: WorkspaceClient, vault: SecretClient, config: SetupConfig):
    account.workspaces.get(config.workspace_id)
    response = workspace.api_client.do(
        "GET",
        "/api/2.0/preview/scim/v2/Me",
        response_headers=["X-Databricks-Org-Id"],
    )
    if str(response.get("X-Databricks-Org-Id")) != str(config.workspace_id):
        raise ValueError("The workspace host and workspace ID do not match")
    workspace.warehouses.get(config.warehouse_id)
    existing = existing_secret_properties(vault)
    if existing is not None and not config.principal_id:
        raise ValueError(
            f"Key Vault already contains {SECRET_NAME}; supply --principal-id to resume "
            "only if it was created by this setup"
        )
    if config.rotate_secret and (existing is None or not config.principal_id):
        raise ValueError("--rotate-secret requires an existing setup and --principal-id")

    if config.principal_id:
        principal = account.service_principals.get(config.principal_id)
        if principal.display_name != config.principal_name:
            raise ValueError("The existing principal name does not match this integration")
    else:
        matches = list(account.service_principals.list(filter=f'displayName eq "{config.principal_name}"'))
        if matches:
            ids = ", ".join(str(item.id) for item in matches)
            raise ValueError(
                f"Service principal name already exists (IDs: {ids}); "
                "verify the intended principal and pass --principal-id to resume"
            )
        principal = account.service_principals.create(display_name=config.principal_name)
        print(f"Created Databricks service principal ID: {principal.id}", flush=True)

    if not principal.id or not principal.id.isascii() or not principal.id.isdigit():
        raise ValueError("Databricks did not return a numeric service principal ID")
    if not principal.application_id:
        raise ValueError(f"Databricks did not return an application ID for principal {principal.id}")
    try:
        client_id = str(UUID(principal.application_id))
    except ValueError as exc:
        raise ValueError("Databricks returned an invalid application ID") from exc
    if principal.active is False or principal.roles:
        raise ValueError("The integration principal must be active and have no account-level roles")

    tags = {
        "databricks-principal-id": principal.id,
        "databricks-client-id": client_id,
        "databricks-workspace-id": str(config.workspace_id),
    }
    if existing is not None:
        if existing.enabled is False or any((existing.tags or {}).get(k) != v for k, v in tags.items()):
            raise ValueError(
                f"The existing {SECRET_NAME} is disabled or belongs to a different integration; "
                "it will not be overwritten"
            )

    assignments = list(account.workspace_assignment.list(config.workspace_id))
    assigned = [
        item for item in assignments
        if item.principal and item.principal.principal_id == int(principal.id)
    ]
    if any(iam.WorkspacePermission.ADMIN in (item.permissions or []) for item in assigned):
        raise ValueError("The integration principal already has workspace administrator access")
    if assigned and not any(iam.WorkspacePermission.USER in (item.permissions or []) for item in assigned):
        raise ValueError("The existing workspace assignment does not grant USER access")
    if not assigned:
        account.workspace_assignment.update(
            config.workspace_id,
            int(principal.id),
            permissions=[iam.WorkspacePermission.USER],
        )

    def grant(securable_type: str, name: str, privileges: list[catalog.Privilege]) -> None:
        workspace.grants.update(
            securable_type,
            name,
            changes=[catalog.PermissionsChange(principal=client_id, add=privileges)],
        )

    grant("catalog", "system", [catalog.Privilege.USE_CATALOG])
    grant("schema", "system.ai", [catalog.Privilege.USE_SCHEMA])
    for schema in ("system.compute", "system.lakeflow", "system.query"):
        grant("schema", schema, [catalog.Privilege.USE_SCHEMA, catalog.Privilege.SELECT])
    grant("mcp_service", "system.ai.genie_one_mcp", [catalog.Privilege.EXECUTE])
    workspace.warehouses.update_permissions(
        config.warehouse_id,
        access_control_list=[
            sql.WarehouseAccessControlRequest(
                service_principal_name=client_id,
                permission_level=sql.WarehousePermissionLevel.CAN_USE,
            )
        ],
    )

    properties = existing
    if existing is None or config.rotate_secret:
        created = account.service_principal_secrets.create(
            principal.id,
            lifetime=f"{config.secret_days * 86400}s",
            scopes=["ai-gateway"],
        )
        if not created.id or not created.secret:
            raise RuntimeError(f"Databricks did not return a usable secret for principal {principal.id}")
        print(f"Created Databricks OAuth secret ID: {created.id}", flush=True)
        try:
            properties = vault.set_secret(SECRET_NAME, created.secret, tags=tags).properties
        except AzureError as exc:
            raise RuntimeError(
                f"Key Vault rejected the secret (HTTP {getattr(exc, 'status_code', 'unknown')}). "
                f"Revoke Databricks secret ID {created.id} for principal {principal.id} "
                "before retrying."
            ) from None
    if not properties or not properties.version:
        raise RuntimeError("The Key Vault secret version was not returned; rerun with --principal-id")
    return principal.id, client_id, properties.version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id", required=True, help="Databricks account UUID")
    parser.add_argument("--account-profile", required=True, help="Databricks account admin profile")
    parser.add_argument("--workspace-profile", required=True, help="Databricks workspace admin profile")
    parser.add_argument("--workspace-host", required=True, help="HTTPS Databricks workspace URL")
    parser.add_argument("--workspace-id", required=True, type=int, help="Numeric Databricks workspace ID")
    parser.add_argument("--warehouse-id", required=True, help="SQL warehouse ID")
    parser.add_argument("--key-vault-name", required=True, help="Azure Key Vault name")
    parser.add_argument("--principal-name", help="Dedicated principal name; defaults to a workspace-specific name")
    parser.add_argument("--principal-id", help="Existing numeric principal ID when resuming")
    parser.add_argument("--secret-days", type=int, default=90, help="OAuth secret lifetime in days (default: 90)")
    parser.add_argument("--rotate-secret", action="store_true", help="Rotate an existing setup's secret")
    args = parser.parse_args()

    try:
        account_id = str(UUID(args.account_id))
        workspace_host = validate_workspace(args.workspace_host, str(args.workspace_id))
    except ValueError as exc:
        parser.error(str(exc))
    name = args.principal_name or f"databricks-platform-intelligence-{args.workspace_id}"
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,128}", name):
        parser.error("principal name must contain 3-128 letters, digits, dots, underscores or hyphens")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,22}[A-Za-z0-9]", args.key_vault_name) or "--" in args.key_vault_name:
        parser.error("invalid Azure Key Vault name")
    if args.workspace_id <= 0 or not re.fullmatch(r"[A-Za-z0-9-]+", args.warehouse_id):
        parser.error("workspace ID and warehouse ID must be valid identifiers")
    if args.principal_id and (not args.principal_id.isascii() or not args.principal_id.isdigit()):
        parser.error("principal ID must contain only digits")
    if not 1 <= args.secret_days <= 365:
        parser.error("secret lifetime must be between 1 and 365 days")

    logging.getLogger("databricks.sdk").setLevel(logging.WARNING)
    account = AccountClient(
        host="https://accounts.azuredatabricks.net",
        account_id=account_id,
        profile=args.account_profile,
    )
    workspace = WorkspaceClient(host=workspace_host, profile=args.workspace_profile)
    config = SetupConfig(
        workspace_id=args.workspace_id,
        warehouse_id=args.warehouse_id,
        principal_name=name,
        principal_id=args.principal_id,
        secret_days=args.secret_days,
        rotate_secret=args.rotate_secret,
    )
    with AzureCliCredential() as credential, SecretClient(
        vault_url=f"https://{args.key_vault_name}.vault.azure.net",
        credential=credential,
    ) as vault:
        principal_id, client_id, secret_version = setup(account, workspace, vault, config)
    print("\nSet these non-secret GitHub repository variables:")
    print(f"DATABRICKS_HOST={workspace_host}")
    print(f"DATABRICKS_WORKSPACE_ID={args.workspace_id}")
    print(f"DATABRICKS_CLIENT_ID={client_id}")
    print(f"DATABRICKS_SECRET_VERSION={secret_version}")
    print(f"To resume or rotate this integration, use --principal-id {principal_id}.")


if __name__ == "__main__":
    main()
