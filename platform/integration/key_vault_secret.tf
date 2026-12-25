ephemeral "azurerm_key_vault_secret" "databricks_client_secret" {
  name         = "databricks-client-secret"
  key_vault_id = data.terraform_remote_state.infra.outputs.key_vault_id
}
