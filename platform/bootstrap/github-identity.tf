resource "azuread_application" "this" {
  display_name = "iac-data-assistant"
}

resource "azuread_service_principal" "this" {
  client_id = azuread_application.this.client_id
}

resource "azuread_application_federated_identity_credential" "this" {

  for_each = {
    main = "repo:AbhiPlatform/platform-intelligence-assistant:ref:refs/heads/main"
    pr   = "repo:AbhiPlatform/platform-intelligence-assistant:pull_request"
  }

  application_id = azuread_application.this.id
  display_name   = "github-${each.key}"
  issuer         = "https://token.actions.githubusercontent.com"
  subject        = each.value
  audiences      = ["api://AzureADTokenExchange"]
}

resource "azurerm_role_assignment" "github_iac_state" {
  scope                = azurerm_storage_account.this.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azuread_service_principal.this.object_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "github_iac_contributor" {
  scope                = azurerm_resource_group.app.id
  role_definition_name = "Contributor"
  principal_id         = azuread_service_principal.this.object_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_assignment" "github_iac_rbac_admin" {
  scope                = azurerm_resource_group.app.id
  role_definition_name = "Role Based Access Control Administrator"
  principal_id         = azuread_service_principal.this.object_id
  principal_type       = "ServicePrincipal"
}
