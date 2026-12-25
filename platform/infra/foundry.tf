resource "azurerm_cognitive_account" "this" {
  name                       = "azure-agent-ais"
  custom_subdomain_name      = "azure-agent-ais"
  location                   = data.azurerm_resource_group.rg.location
  resource_group_name        = data.azurerm_resource_group.rg.name
  kind                       = "AIServices"
  sku_name                   = "S0"
  project_management_enabled = true
  tags                       = local.component_tags["ai"]

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_account_project" "this" {
  name                 = "azure-agent-proj"
  cognitive_account_id = azurerm_cognitive_account.this.id
  location             = data.azurerm_resource_group.rg.location
  tags                 = local.component_tags["ai"]

  identity {
    type = "SystemAssigned"
  }
}
