# The network is found by its tags, so this layer does not read the other one's state.
data "aws_vpc" "this" {
  tags = {
    project = var.project
    layer   = "10-network"
  }
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.this.id]
  }

  tags = {
    "karpenter.sh/discovery" = var.project
  }
}

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.31.0"

  name               = var.project
  kubernetes_version = var.kubernetes_version

  # Without this, an old version silently moves to extended support, at six times the price.
  upgrade_policy = { support_type = "STANDARD" }

  vpc_id     = data.aws_vpc.this.id
  subnet_ids = data.aws_subnets.private.ids

  endpoint_public_access       = true
  endpoint_public_access_cidrs = var.admin_cidrs

  # Whoever creates the cluster administers it. Services never use this access.
  enable_cluster_creator_admin_permissions = true

  # EKS already encrypts its data with a key owned by AWS, at no cost. A customer key
  # would remain for at least seven days after each time the cluster is destroyed.
  create_kms_key    = false
  encryption_config = null

  # Charged by volume. Turn on only while investigating the control plane.
  enabled_log_types           = []
  create_cloudwatch_log_group = false

  # Pod Identity replaces the older mechanism based on an OIDC provider per cluster.
  enable_irsa = false

  addons = {
    coredns    = {}
    kube-proxy = {}
    vpc-cni    = { before_compute = true }
    eks-pod-identity-agent = {
      before_compute = true
    }
    aws-ebs-csi-driver = {
      pod_identity_association = [{
        role_arn        = aws_iam_role.ebs_csi.arn
        service_account = "ebs-csi-controller-sa"
      }]
    }
  }

  # Fixed nodes for what must run before Karpenter: Karpenter itself, DNS and Argo CD.
  eks_managed_node_groups = {
    base = {
      ami_type       = "BOTTLEROCKET_x86_64"
      instance_types = ["t3.large"]
      min_size       = 2
      desired_size   = 2
      max_size       = 3

      labels = { "karpenter.sh/controller" = "true" }
    }
  }

  node_security_group_tags = {
    "karpenter.sh/discovery" = var.project
  }
}

module "karpenter" {
  source  = "terraform-aws-modules/eks/aws//modules/karpenter"
  version = "21.31.0"

  cluster_name                  = module.eks.cluster_name
  node_iam_role_name            = "${var.project}-karpenter-node"
  node_iam_role_use_name_prefix = false
}

# Lets the storage driver create disks for the pods.
resource "aws_iam_role" "ebs_csi" {
  name = "${var.project}-ebs-csi"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = ["sts:AssumeRole", "sts:TagSession"]
      Principal = { Service = "pods.eks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ebs_csi" {
  role       = aws_iam_role.ebs_csi.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEBSCSIDriverPolicyV2"
}
