variable "project" {
  description = "Cluster name, resource prefix and value of the cost tag."
  type        = string
  default     = "atalaia"
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "kubernetes_version" {
  description = "Kubernetes version. 1.36 has standard support until 2027-08-02."
  type        = string
  default     = "1.36"
}

variable "admin_cidrs" {
  description = "Addresses that may reach the cluster API from the internet, such as [\"203.0.113.7/32\"]."
  type        = list(string)

  validation {
    condition     = length(var.admin_cidrs) > 0 && alltrue([for c in var.admin_cidrs : can(cidrhost(c, 0))])
    error_message = "Provide at least one valid range, such as 203.0.113.7/32."
  }

  validation {
    condition     = alltrue([for c in var.admin_cidrs : try(tonumber(split("/", c)[1]) >= 24, false)])
    error_message = "Each range must be /24 or smaller. The cluster API must not be open to the internet."
  }
}
