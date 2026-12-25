output "name" {
  description = "Cluster name, used by `aws eks update-kubeconfig`."
  value       = module.eks.cluster_name
}

output "karpenter_node_role" {
  description = "Role that the Karpenter node class refers to."
  value       = module.karpenter.node_iam_role_name
}

output "karpenter_queue" {
  description = "Queue where AWS announces that a Spot node will be taken back."
  value       = module.karpenter.queue_name
}
