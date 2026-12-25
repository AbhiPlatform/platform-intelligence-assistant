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

1. Use the existing Foundry infrastructure and its Terraform state. Do not recreate deployed resources.
2. Assign a Databricks service principal to the workspace, enable the required system schemas and Genie One MCP, and follow [the administrator grant instructions](platform/integration/databricks-admin-setup.sql).
3. Store the principal's OAuth secret in Key Vault as `databricks-client-secret`. The deployment identity needs access to the secret, state and Foundry project connection. Set the GitHub variables `DATABRICKS_HOST`, `DATABRICKS_WORKSPACE_ID`, `DATABRICKS_CLIENT_ID` and `DATABRICKS_SECRET_VERSION`, along with the existing `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID`.
4. After the integration workflow is available on `main`, run it manually with **apply** unchecked to review a plan. Run it again with **apply** checked to generate and apply a fresh plan.
5. Add intended users to `azure-users-grp`. From the repository root, sign in with an identity allowed to create agents and register the agent:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements.txt
   az login
   $env:FOUNDRY_PROJECT_ENDPOINT = "https://<foundry-account>.services.ai.azure.com/api/projects/<project>"
   $env:DATABRICKS_HOST = "https://<workspace-host>"
   $env:DATABRICKS_WORKSPACE_ID = "<workspace-id>"
   .\.venv\Scripts\python -m agent.agent
   ```

Open `databricks-platform-operations-copilot` in Foundry Playground. To register and ask a test question from the command line, add `--question "Why are Databricks jobs failing?"` to the final command. Set `MODEL_DEPLOYMENT` if the deployed model is not named `gpt-5-mini`.

## Security and operations

- **Governed data access:** Unity Catalog grants control the data available to the shared Databricks service principal. Agent users can see its returned data; Databricks does not identify the individual who asked. Review the principal's existing grants separately, because the prompt alone does not enforce read-only access.
- **Secret handling:** Terraform reads the Key Vault secret as an ephemeral value and sends it through a write-only field. Foundry stores the shared credential. Rotate the secret in Key Vault and update `DATABRICKS_SECRET_VERSION` before rerunning the integration workflow.
- **Deployment controls:** GitHub Actions uses OIDC instead of a stored Azure deployment secret. Integration changes require a manual workflow run.
- **Current validation:** Terraform validation and agent unit tests are included. The Foundry OAuth client-credentials connection is a preview feature, and a live Databricks conversation still needs end-to-end verification.
- **Network posture:** The state account and Key Vault allow public network access under time-limited [security exceptions](.trivyignore.yaml). The Foundry account also permits public access and local authentication; private networking is not configured.
