resource "azurerm_storage_account" "this" {
  name                            = "iac-platform-intelligence-assistant"
  resource_group_name             = azurerm_resource_group.this.name
  location                        = azurerm_resource_group.this.location
  account_tier                    = "Standard"
  account_replication_type        = "ZRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  default_to_oauth_authentication = true
  tags                            = local.tags

  blob_properties {

    versioning_enabled = true

    delete_retention_policy {
      days = 30
    }

    container_delete_retention_policy {
      days = 30
    }
  }
}

resource "azurerm_storage_container" "this" {
  name                  = "tfstate"
  storage_account_id    = azurerm_storage_account.this.id
  container_access_type = "private"
}

resource "azurerm_management_lock" "this" {
  name       = "azure-tfstate-st-lock"
  scope      = azurerm_storage_account.this.id
  lock_level = "CanNotDelete"
}

resource "azurerm_role_assignment" "state_contributor" {
  for_each             = toset(var.state_contributors)
  principal_id         = each.value
  role_definition_name = "Storage Blob Data Contributor"
  scope                = azurerm_storage_account.this.id
}
