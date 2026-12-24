variable "project" {
  description = "The project name"
  type        = string
  default     = "platform-intelligence-assistant"
}

variable "tags" {
  description = "A map of tags to apply to the resources"
  type        = map(string)
}

variable "state_contributors" {
  description = "A list of users who can contribute to the state"
  type        = list(string)
  default     = []
}
