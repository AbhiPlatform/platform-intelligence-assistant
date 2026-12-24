resource "azurerm_resource_group" "rg" {
  name     = "azure-tfstate-rg"
  location = local.location
  tags     = local.tags
}

resource "azurerm_resource_group" "app" {
  name     = "azure-platform-rg"
  location = local.location
  tags     = merge({ project = var.project, managed_by = "terraform" }, var.tags)
}
