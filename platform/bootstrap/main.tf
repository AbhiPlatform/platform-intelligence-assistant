locals {
  subscription_id = "18c8d488-9b69-4619-ab58-724f279fe48e"
  tags = merge(
  { project = var.project, component = "state", managed_by = "terraform" }, var.tags)
  location = "swedencentral"
}

provider "azurerm" {
  features {}
  subscription_id = local.subscription_id
}
