data "terraform_remote_state" "infra" {
  backend = "azurerm"
  config = {
    subscription_id      = "18c8d488-9b69-4619-ab58-724f279fe48e"
    resource_group_name  = "azure-tfstate-rg"
    storage_account_name = "platformstate1"
    container_name       = "tfstate"
    key                  = "platform/infra/terraform.tfstate"
    use_azuread_auth     = true
  }
}

locals {
  host = trimsuffix(var.databricks_host, "/")
}
