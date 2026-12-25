variable "project" {
  description = "The project name"
  type        = string
  default     = "platform-intelligence-assistant"
}

variable "tags" {
  description = "A map of tags to apply to the resources"
  type        = map(string)
}

variable "state_storage_account_name" {
  description = "Globally unique storage account name for Terraform state."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,24}$", var.state_storage_account_name))
    error_message = "The state storage account name must contain 3 to 24 lowercase letters or digits."
  }
}

variable "state_contributors" {
  description = "A list of users who can contribute to the state"
  type        = list(string)
  default     = []
}
