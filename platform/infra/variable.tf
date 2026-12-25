variable "project" {
  description = "The project name"
  type        = string
  default     = "platform-intelligence-assistant"
}

variable "model_name" {
  description = "Model to deploy in Foundry"
  type        = string
  default     = "gpt-4o-mini"
}

variable "model_version" {
  description = "Version of the model to deploy"
  type        = string
  default     = "2024-07-18"
}

variable "users_group_object_id" {
  description = "Optional. Object ID of an existing Entra group to use instead of creating one."
  type        = string
  default     = ""
}
