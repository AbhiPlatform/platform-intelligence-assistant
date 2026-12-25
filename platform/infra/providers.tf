provider "azurerm" {
  features {}
  subscription_id = local.subscription_id

  # The deployment identity cannot register resource providers; register them once (see README).
  resource_provider_registrations = "none"
}

provider "azuread" {}
