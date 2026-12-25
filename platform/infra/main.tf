data "azuread_client_config" "current" {}

data "azurerm_client_config" "current" {}

locals {
  tags = merge(
    { project = var.project, managed_by = "terraform" },
    local.additional_tags,
  )

  component_tags = {
    for c in ["ai", "security"] :
    c => merge(local.tags, { component = c })
  }
}
