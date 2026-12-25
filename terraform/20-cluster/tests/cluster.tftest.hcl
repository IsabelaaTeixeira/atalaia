# Runs with mock providers: never reaches AWS and creates no resources.
mock_provider "aws" {
  mock_data "aws_iam_policy_document" {
    defaults = { json = "{}" }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333", arn = "arn:aws:iam::111122223333:user/test" }
  }
  mock_data "aws_iam_session_context" {
    defaults = { issuer_arn = "arn:aws:iam::111122223333:user/test" }
  }
  mock_data "aws_partition" {
    defaults = { partition = "aws", dns_suffix = "amazonaws.com" }
  }
  mock_data "aws_vpc" {
    defaults = { id = "vpc-1" }
  }
  mock_data "aws_subnets" {
    defaults = { ids = ["subnet-a", "subnet-b", "subnet-c"] }
  }
}
mock_provider "tls" {}
mock_provider "time" {}

variables {
  admin_cidrs = ["203.0.113.7/32"]
}

run "cluster_uses_the_chosen_version" {
  command = plan

  assert {
    condition     = module.eks.cluster_version == "1.36" && output.name == "atalaia"
    error_message = "The cluster must use the version and name given."
  }
}

run "cluster_leaves_no_paid_leftovers" {
  command = plan

  assert {
    condition     = module.eks.kms_key_arn == null
    error_message = "A customer key would stay behind for days after each destruction."
  }

  assert {
    condition     = module.eks.cloudwatch_log_group_name == null
    error_message = "Control plane logs are charged by volume and must stay off."
  }
}

run "base_nodes_are_few_and_reserved_for_the_platform" {
  command = plan

  assert {
    condition     = keys(module.eks.eks_managed_node_groups) == ["base"]
    error_message = "Only the base group is fixed. Karpenter creates every other node."
  }
}

run "essential_addons_are_installed" {
  command = plan

  assert {
    condition = toset(keys(module.eks.cluster_addons)) == toset([
      "aws-ebs-csi-driver", "coredns", "eks-pod-identity-agent", "kube-proxy", "vpc-cni",
    ])
    error_message = "The cluster is missing an essential addon, or has an unexpected one."
  }
}

run "karpenter_has_its_own_identity" {
  command = plan

  assert {
    condition     = module.karpenter.namespace == "kube-system" && module.karpenter.service_account == "karpenter"
    error_message = "The Karpenter role must be tied to its service account."
  }

  assert {
    condition     = output.karpenter_node_role == "atalaia-karpenter-node"
    error_message = "The node class refers to this role by name."
  }
}

run "refuses_an_api_open_to_the_internet" {
  command = plan

  variables {
    admin_cidrs = ["0.0.0.0/0"]
  }

  expect_failures = [var.admin_cidrs]
}

run "refuses_an_empty_list_of_addresses" {
  command = plan

  variables {
    admin_cidrs = []
  }

  expect_failures = [var.admin_cidrs]
}
