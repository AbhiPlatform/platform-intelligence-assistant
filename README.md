# Platform Intelligence Assistant

Ask questions about an existing Azure Databricks workspace in natural language. A Microsoft Foundry agent uses Databricks Genie One MCP to retrieve governed data about jobs, queries and compute.

The project brings conversational investigation, governed data access and repeatable Azure deployment together without building a custom application or replacing the existing Databricks platform.

![How the assistant works](docs/high-level.svg)

**Example questions**

- Why are Databricks jobs failing?
- Which warehouses are being used?
- Summarize recent job and query activity.

## How it works

1. An authorized administrator asks a question in Foundry Playground.
2. The Foundry agent calls Genie One MCP through a project connection authenticated as a Databricks service principal.
3. Genie queries data available to that principal and returns a response. Unity Catalog controls its access to the MCP service and system tables.
4. The agent explains the result or reports that no data was available. Answers should be checked against their sources.

The project connects to an **existing** Databricks workspace. It does not create a workspace, custom front end or application server.

## Architecture

| Component | Responsibility |
|---|---|
| Microsoft Foundry | Hosts the prompt agent, model deployment and Playground |
| Databricks Genie One MCP | Retrieves information from the existing workspace |
| Unity Catalog | Governs the service principal's access |
| Azure Key Vault | Stores the Databricks OAuth secret used to configure the connection |
| Terraform and Azure Storage | Provision resources and store state |
| GitHub Actions and Entra ID | Run checks and authenticate deployments using OIDC |

### Azure infrastructure design

![Azure infrastructure design](docs/azure-infrastructure.svg)

- **Bootstrap:** Creates the Azure resource groups, state storage and GitHub deployment identity. GitHub Actions authenticates with Entra ID using OIDC.
- **Infrastructure:** Provisions the Foundry account and project, model deployment, Key Vault and project access for the Entra users group.
- **Integration:** Reads the existing infra outputs and configures a Foundry connection to the existing Databricks workspace. Its Terraform state is separate from the infra state.
- **Agent:** Registered separately with the included Python command and used through Foundry Playground.

Infra changes under `platform/infra` are applied on pushes to `main`. The integration workflow is manually dispatched and defaults to a plan. Bootstrap state is local by default; locate the existing state and reconcile credentials created outside Terraform before changing bootstrap.

## Setup and use

### 1. Prepare access

Use the existing Foundry infrastructure and Terraform state; do not recreate deployed resources. In Databricks, enable Genie One MCP and the `system.ai`, `system.compute`, `system.lakeflow` and `system.query` schemas, and identify a SQL warehouse.

The administrator running setup needs Databricks account and workspace administration access, permission to grant access to those Unity Catalog objects and the warehouse, and Key Vault permission to read and set secrets. Install Python, the [Databricks CLI](https://learn.microsoft.com/azure/databricks/dev-tools/cli/install) and Azure CLI. From the repository root, prepare the environment and sign in:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
az login
databricks auth login --host https://accounts.azuredatabricks.net --account-id "<databricks-account-id>" --profile ACCOUNT
databricks auth login --host "https://<workspace-host>" --profile WORKSPACE
```

### 2. Connect Databricks

Run this command on the administrator's machine, replacing the placeholders:

```powershell
.\.venv\Scripts\python -m agent.setup_databricks `
  --account-id "<databricks-account-id>" `
  --account-profile ACCOUNT `
  --workspace-profile WORKSPACE `
  --workspace-host "https://<workspace-host>" `
  --workspace-id "<workspace-id>" `
  --warehouse-id "<warehouse-id>" `
  --key-vault-name "<key-vault-name>"
```

The command creates a dedicated Databricks-managed service principal, assigns it to the workspace, grants access to the specified system schemas, Genie One MCP and warehouse, and stores its scoped OAuth secret in Key Vault as `databricks-client-secret`. It prints the principal and secret IDs and non-secret settings, not the credential. Save those IDs for recovery and rotation. Each deployment configures one Databricks connection and uses this fixed Key Vault secret name.

If setup stops partway through, rerun the command with `--principal-id <principal-id>` to resume. It will not overwrite an existing secret unless the existing integration is identified and `--rotate-secret` is specified. The secret expires after 90 days by default; to rotate it, rerun with both options, update `DATABRICKS_SECRET_VERSION` with the new output, and apply the integration workflow again. After verifying the new connection, revoke the previous Databricks secret. If Key Vault storage fails, revoke the secret ID printed by the command before retrying.

### 3. Deploy the connection and agent

1. Copy the four non-secret settings printed by setup to the GitHub repository variables: `DATABRICKS_HOST`, `DATABRICKS_WORKSPACE_ID`, `DATABRICKS_CLIENT_ID` and `DATABRICKS_SECRET_VERSION`. The existing Azure variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID` are also required. The deployment identity needs access to the secret, state and Foundry project connection.
2. After the integration workflow is available on `main`, run it manually with **apply** unchecked to review a plan. Run it again with **apply** checked to generate and apply a fresh plan.
3. Add intended users to `azure-users-grp`. Sign in with an identity allowed to create agents and register the agent:

   ```powershell
   az login
   $env:FOUNDRY_PROJECT_ENDPOINT = "https://<foundry-account>.services.ai.azure.com/api/projects/<project>"
   $env:DATABRICKS_HOST = "https://<workspace-host>"
   $env:DATABRICKS_WORKSPACE_ID = "<workspace-id>"
   .\.venv\Scripts\python -m agent.agent
   ```

Open `databricks-platform-operations-copilot` in Foundry Playground. To register and ask a test question from the command line, add `--question "Why are Databricks jobs failing?"` to the final command. Set `MODEL_DEPLOYMENT` if the deployed model is not named `gpt-5-mini`.

## Security and operations

- **Governed data access:** Unity Catalog grants control the data available to the shared Databricks service principal. Agent users can see its returned data; Databricks does not identify the individual who asked. Review the principal's existing grants separately, because the prompt alone does not enforce read-only access.
- **Secret handling:** Terraform reads the Key Vault secret as an ephemeral value and sends it through a write-only field. Foundry stores the shared credential. Rotate the Databricks secret using the setup command and rerun the integration workflow as described above.
- **Deployment controls:** GitHub Actions uses OIDC instead of a stored Azure deployment secret. Integration changes require a manual workflow run.
- **Verification:** Terraform validation and agent unit tests are included. The Foundry OAuth client-credentials connection uses a preview feature; after deployment, verify the integration with a real Databricks question in Playground.
- **Network posture:** The state account and Key Vault allow public network access under time-limited [security exceptions](.trivyignore.yaml). The Foundry account also permits public access and local authentication; private networking is not configured.
