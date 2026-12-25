variable "project" {
  description = "Resource prefix and value of the cost tag."
  type        = string
  default     = "atalaia"
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "monthly_limit_usd" {
  description = "Monthly budget limit, in US dollars."
  type        = number

  validation {
    condition     = var.monthly_limit_usd > 0
    error_message = "The monthly limit must be greater than zero."
  }
}

variable "alert_email" {
  description = "Email address that receives the budget alerts."
  type        = string
  sensitive   = true

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "Provide a valid email address."
  }
}

variable "github" {
  description = "GitHub owner and repository, with the numeric IDs used in the OIDC token."
  type = object({
    owner         = string
    owner_id      = number
    repository    = string
    repository_id = number
  })
}
