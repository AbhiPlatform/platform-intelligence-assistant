output "resource_group" {
  value = data.azurerm_resource_group.rg.name
}

output "key_vault_id" {
  value = azurerm_key_vault.this.id
}

output "key_vault_name" {
  value = azurerm_key_vault.this.name
}

output "foundry_project_id" {
  value = azurerm_cognitive_account_project.this.id
}

output "foundry_project_endpoint" {
  value = "https://${azurerm_cognitive_account.this.custom_subdomain_name}.services.ai.azure.com/api/projects/${azurerm_cognitive_account_project.this.name}"
}

output "model_deployment" {
  value = azurerm_cognitive_deployment.this.name
}

output "users_group_object_id" {
  value = local.users_group_object_id
}
