# platform-intelligence-assistant

## Bootstrap

Confirm `subscription_id` in `platform/bootstrap/main.tf` is the intended Azure subscription. Pick a globally unique storage account name (3 to 24 lowercase letters and digits), then run the first apply locally:

```powershell
cd platform\bootstrap
az login
terraform init
terraform apply -var "state_storage_account_name=platformstate1" -var "tags={}"
```

This creates the state storage account and the `iac-data-assistant` GitHub identity. Both `main` and pull requests in this repository can use that identity, so restrict workflow changes to trusted contributors.

### Move bootstrap state into Azure

Until the state moves, it exists only on your machine. Add `platform/bootstrap/backend.tf`, using the same subscription as `main.tf`:

```hcl
terraform {
  backend "azurerm" {
    subscription_id      = "<subscription-id>"
    resource_group_name  = "azure-tfstate-rg"
    storage_account_name = "platformstate1"
    container_name       = "tfstate"
    key                  = "platform/bootstrap/terraform.tfstate"
    use_azuread_auth     = true
  }
}
```

Then run `terraform init -migrate-state`, confirm the migration, and commit `backend.tf`. Keep the old local state file until `terraform plan` shows no unexpected changes.

## Terraform plan in pull requests

The **bootstrap** workflow runs `terraform plan` for changes under `platform/bootstrap` and posts the result as a pull request comment, using [tfcmt](https://github.com/suzuki-shunsuke/tfcmt) with the template in [tfcmt.yml](tfcmt.yml). The comment lists the resources to create, update, destroy or replace, with the full plan collapsed below, and is updated on each push. A plan with no changes posts no comment, and a failed plan posts the error. It never applies. It skips until these GitHub variables are set, and for pull requests from forks:

| Variable | Value |
|---|---|
| `AZURE_CLIENT_ID` | `github_client_id` output of the bootstrap stack |
| `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | your tenant and subscription |
| `TFSTATE_SA` | the state storage account name |

Set them only after the state has moved, otherwise the plan would list every resource as new. The plan skips refresh because the deployment identity cannot read the state resource group or Entra objects, so it shows configuration changes but not drift.

## Infra stack

`platform/infra` creates the Foundry account and project, the model deployment, a Key Vault, and Entra access for the agent's users. It deploys into the `azure-platform-rg` resource group that bootstrap creates, and stores state at `platform/infra/terraform.tfstate`.

Before the first run:

1. Set `storage_account_name` in `platform/infra/versions.tf` to the account name used for bootstrap (currently `platformstate1`).
2. Set the people who get access in `platform/infra/locals.tf`: `group_member_object_ids` (use the agent) and `secrets_admin_object_ids` (store the Databricks client secret).
3. Register the resource providers once, because the deployment identity cannot: `az provider register --namespace Microsoft.CognitiveServices` and `az provider register --namespace Microsoft.KeyVault`.
4. Terraform creates the `azure-users-grp` Entra group, which needs the Microsoft Graph permission `Group.ReadWrite.All` for the GitHub identity. To avoid that, create the group yourself and set `users_group_object_id` in `variable.tf`.

The **infra** workflow plans on pull requests, with the same comment as bootstrap, and applies on pushes to `main`, posting the apply result with the same template. It uses the same GitHub variables as bootstrap, except `TFSTATE_SA`. The Key Vault and the state storage account allow public network access so GitHub-hosted runners can reach them. The security scan reports both as critical, so they are listed as time-limited exceptions in [.trivyignore.yaml](.trivyignore.yaml). The exceptions expire on 2027-03-25, after which the scan fails again until they are reviewed or the access is restricted.