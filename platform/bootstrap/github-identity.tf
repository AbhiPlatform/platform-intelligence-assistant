resource "azuread_application" "this" {
  display_name = "iac-data-assistant"
}

resource "azuread_service_principal" "this" {
  client_id = azuread_application.this.client_id
}

resource "azuread_federated_identity_credential" "this" {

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

resource "azuread_role_assignment" "github_iac_state" {
  object_id            = azuread_service_principal.this.object_id
  role_definition_name = "storage blob data contributor"
  scope                = azuread_service_principal.this.id
}

resource "azuread_role_assignment" "github_iac_rbac_admin" {
  object_id            = azuread_service_principal.this.object_id
  role_definition_name = "storage blob data reader"
  scope                = azuread_service_principal.this.id
}
