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

variable "cidr" {
  description = "Address range of the network."
  type        = string
  default     = "10.0.0.0/16"

  validation {
    condition     = can(cidrhost(var.cidr, 0)) && endswith(var.cidr, "/16")
    error_message = "Provide a valid /16 range, such as 10.0.0.0/16."
  }
}

variable "nat_per_zone" {
  description = "One NAT gateway per zone. Costs three times more, but a failed zone does not cut the others off."
  type        = bool
  default     = false
}
