# Runs with a mock provider: never reaches AWS and creates no resources.
mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["us-east-1a", "us-east-1b", "us-east-1c", "us-east-1d"] }
  }
}

run "uses_three_zones" {
  command = plan

  assert {
    condition     = output.zones == tolist(["us-east-1a", "us-east-1b", "us-east-1c"])
    error_message = "The network must span exactly three zones."
  }

  assert {
    condition     = length(module.vpc.private_subnet_objects) == 3 && length(module.vpc.public_subnet_objects) == 3
    error_message = "Each zone needs a private and a public subnet."
  }
}

run "laboratory_pays_for_one_nat" {
  command = plan

  assert {
    condition     = length(module.vpc.natgw_interface_ids) == 1
    error_message = "The default must create a single NAT gateway."
  }
}

run "production_option_has_one_nat_per_zone" {
  command = plan

  variables {
    nat_per_zone = true
  }

  assert {
    condition     = length(module.vpc.natgw_interface_ids) == 3
    error_message = "nat_per_zone must create one NAT gateway in each zone."
  }
}

run "nodes_do_not_get_public_addresses" {
  command = plan

  assert {
    condition     = alltrue([for s in module.vpc.private_subnet_objects : s.map_public_ip_on_launch != true])
    error_message = "Private subnets must not hand out public addresses."
  }
}

run "karpenter_and_load_balancers_find_their_subnets" {
  command = plan

  assert {
    condition     = alltrue([for s in module.vpc.private_subnet_objects : s.tags["karpenter.sh/discovery"] == "atalaia"])
    error_message = "Karpenter finds the private subnets by this tag."
  }

  assert {
    condition     = alltrue([for s in module.vpc.public_subnet_objects : s.tags["kubernetes.io/role/elb"] == "1"])
    error_message = "Public load balancers find their subnets by this tag."
  }
}

run "refuses_a_small_range" {
  command = plan

  variables {
    cidr = "10.0.0.0/24"
  }

  expect_failures = [var.cidr]
}
