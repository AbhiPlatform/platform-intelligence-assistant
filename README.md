# platform-intelligence-assistant

## Bootstrap

Confirm `subscription_id` in `platform/bootstrap/main.tf` is the intended Azure subscription. Pick a globally unique storage account name (3 to 24 lowercase letters and digits), then run the first apply locally:

```powershell
cd platform\bootstrap
az login
terraform init
terraform apply -var "state_storage_account_name=<storage-account-name>" -var "tags={}"
```

This creates the state storage account and the `iac-data-assistant` GitHub identity. Both `main` and pull requests in this repository can use that identity, so restrict workflow changes to trusted contributors.

### Move bootstrap state into Azure

Until the state moves, it exists only on your machine. Add `platform/bootstrap/backend.tf`, using the same subscription as `main.tf`:

```hcl
terraform {
  backend "azurerm" {
    subscription_id      = "<subscription-id>"
    resource_group_name  = "azure-tfstate-rg"
    storage_account_name = "<storage-account-name>"
    container_name       = "tfstate"
    key                  = "platform/bootstrap/terraform.tfstate"
    use_azuread_auth     = true
  }
}
```

Then run `terraform init -migrate-state`, confirm the migration, and commit `backend.tf`. Keep the old local state file until `terraform plan` shows no unexpected changes.

## Terraform plan in pull requests

The **bootstrap** workflow runs `terraform plan` for changes under `platform/bootstrap` and posts the result as a pull request comment (updated on each push) and a job summary. It never applies. It skips until these GitHub variables are set, and for pull requests from forks:

| Variable | Value |
|---|---|
| `AZURE_CLIENT_ID` | `github_client_id` output of the bootstrap stack |
| `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | your tenant and subscription |
| `TFSTATE_SA` | the state storage account name |

Set them only after the state has moved, otherwise the plan would list every resource as new. The plan skips refresh because the deployment identity cannot read the state resource group or Entra objects, so it shows configuration changes but not drift.