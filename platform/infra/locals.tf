locals {
  subscription_id = "18c8d488-9b69-4619-ab58-724f279fe48e"

  # Entra object IDs: az ad signed-in-user show --query id -o tsv
  group_member_object_ids  = []
  secrets_admin_object_ids = []

  # "user" for the portal playground; "consumer" for agent endpoints only.
  users_foundry_role = "user"

  additional_tags = {
    owner       = "platform-team"
    cost_center = "portfolio"
  }
}
