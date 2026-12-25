terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.0"
    }
  }

  backend "azurerm" {
    subscription_id      = "18c8d488-9b69-4619-ab58-724f279fe48e"
    resource_group_name  = "azure-tfstate-rg"
    storage_account_name = "platformstate1"
    container_name       = "tfstate"
    key                  = "platform/infra/terraform.tfstate"
    use_azuread_auth     = true
  }
}
