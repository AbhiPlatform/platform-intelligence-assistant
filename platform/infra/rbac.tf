locals {
  foundry_role_ids = {
    user     = "53ca6127-db72-4b80-b1b0-d745d6d5456d" # Foundry User: open the project, use the playground
    consumer = "eed3b665-ab3a-47b6-8f48-c9382fb1dad6" # Foundry Agent Consumer: call agent endpoints only
  }
  users_foundry_role_id = "/subscriptions/${local.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/${local.foundry_role_ids[local.users_foundry_role]}"
}

# The users group gets access at project scope, not the whole Foundry account.
resource "azurerm_role_assignment" "users_foundry" {
  scope              = azurerm_cognitive_account_project.this.id
  role_definition_id = local.users_foundry_role_id
  principal_id       = local.users_group_object_id
  principal_type     = "Group"
}

# The deployment identity reads the Databricks client secret from the vault (integration stack).
resource "azurerm_role_assignment" "deployer_kv_secrets_user" {
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = data.azurerm_client_config.current.object_id
}

# People who store and rotate the Databricks client secret.
resource "azurerm_role_assignment" "kv_secrets_officers" {
  for_each             = toset(local.secrets_admin_object_ids)
  scope                = azurerm_key_vault.this.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = each.value
}
