# Create the users group here (the deployment identity needs Graph Group.ReadWrite.All),
# or set users_group_object_id to use an existing group.
resource "azuread_group" "this" {
  count            = var.users_group_object_id == "" ? 1 : 0
  display_name     = "azure-users-grp"
  description      = "Platform administrators who can use the Platform Intelligence Assistant."
  security_enabled = true
  owners           = [data.azuread_client_config.current.object_id]
}

resource "azuread_group_member" "this" {
  for_each         = var.users_group_object_id == "" ? toset(local.group_member_object_ids) : toset([])
  group_object_id  = azuread_group.this[0].object_id
  member_object_id = each.value
}

locals {
  users_group_object_id = var.users_group_object_id != "" ? var.users_group_object_id : azuread_group.this[0].object_id
}
