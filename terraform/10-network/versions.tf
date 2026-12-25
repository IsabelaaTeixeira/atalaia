terraform {
  required_version = ">= 1.11, < 2.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      project    = var.project
      layer      = "10-network"
      permanent  = "no" # the search for forgotten resources reports whatever is left with this value
      managed_by = "terraform"
    }
  }
}
