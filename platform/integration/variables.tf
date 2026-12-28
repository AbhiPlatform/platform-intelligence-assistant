variable "subscription_id" {
  type        = string
  description = "Subscription containing the Foundry project."
}

variable "databricks_host" {
  type        = string
  description = "HTTPS URL of the existing Databricks workspace."
  validation {
    condition     = can(regex("^https://[a-zA-Z0-9][a-zA-Z0-9.-]*(:[0-9]+)?/?$", var.databricks_host))
    error_message = "databricks_host must be an HTTPS workspace URL without a path, query or credentials."
  }
}

variable "databricks_workspace_id" {
  type        = string
  description = "Numeric workspace ID (the o= value in the workspace URL)."
  validation {
    condition     = can(regex("^[0-9]+$", var.databricks_workspace_id))
    error_message = "databricks_workspace_id must contain only digits."
  }
}

variable "databricks_client_id" {
  type        = string
  description = "Application ID of the Databricks integration service principal."
  validation {
    condition     = length(trimspace(var.databricks_client_id)) > 0
    error_message = "databricks_client_id must not be empty."
  }
}

variable "databricks_client_secret_version" {
  type        = string
  default     = "v1"
  description = "Change after rotating the Key Vault secret to update the connection."
}
