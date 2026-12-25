output "zones" {
  description = "Availability zones in use."
  value       = local.zones
}

output "vpc_id" {
  description = "Network that the cluster joins."
  value       = module.vpc.vpc_id
}

output "private_subnet_ids" {
  description = "Subnets for the nodes and pods."
  value       = module.vpc.private_subnets
}
