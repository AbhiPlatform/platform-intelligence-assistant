terraform {
  required_version = ">= 1.11"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.0"
    }
  }

  backend "azurerm" {
    subscription_id      = "18c8d488-9b69-4619-ab58-724f279fe48e"
    resource_group_name  = "azure-tfstate-rg"
    storage_account_name = "platformstate1"
    container_name       = "tfstate"
    key                  = "platform/integration/terraform.tfstate"
    use_azuread_auth     = true
  }
}
