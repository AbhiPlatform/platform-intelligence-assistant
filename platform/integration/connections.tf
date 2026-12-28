resource "azapi_resource" "this" {
  type      = "Microsoft.CognitiveServices/accounts/projects/connections@2025-04-01-preview"
  name      = "databricks-genie-one"
  parent_id = data.terraform_remote_state.infra.outputs.foundry_project_id

  schema_validation_enabled = false
  response_export_values    = []

  body = {
    properties = {
      category = "RemoteTool"
      target   = "${local.host}/ai-gateway/mcp-services/system.ai.genie_one_mcp?o=${var.databricks_workspace_id}"
      authType = "OAuth2ClientCredentials"
      tokenUrl = "${local.host}/oidc/v1/token"
      scopes   = ["ai-gateway"]
      credentials = {
        clientId = var.databricks_client_id
      }
    }
  }

  sensitive_body = {
    properties = {
      credentials = {
        clientSecret = ephemeral.azurerm_key_vault_secret.databricks_client_secret.value
      }
    }
  }

  sensitive_body_version = {
    "properties.credentials.clientSecret" = var.databricks_client_secret_version
  }
}
