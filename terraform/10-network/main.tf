data "aws_availability_zones" "available" {
  state = "available"

  filter { # leaves out local zones, which lack many services
    name   = "opt-in-status"
    values = ["opt-in-not-required"]
  }
}

locals {
  zones = slice(data.aws_availability_zones.available.names, 0, 3)
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.9.0"

  name = var.project
  cidr = var.cidr
  azs  = local.zones

  # Pods take addresses from the private subnets, so those are much larger.
  private_subnets = [for i in range(3) : cidrsubnet(var.cidr, 4, i)]      # 4,096 addresses each
  public_subnets  = [for i in range(3) : cidrsubnet(var.cidr, 8, 48 + i)] # 256 addresses each

  enable_nat_gateway     = true
  single_nat_gateway     = !var.nat_per_zone
  one_nat_gateway_per_az = var.nat_per_zone

  public_subnet_tags = {
    "kubernetes.io/role/elb" = "1"
  }
  private_subnet_tags = {
    "kubernetes.io/role/internal-elb" = "1"
    "karpenter.sh/discovery"          = var.project
  }
}

# Traffic to S3 leaves through this free path instead of paying for the NAT gateway.
# Image layers, logs and traces are the largest transfers here, and they all use S3.
resource "aws_vpc_endpoint" "s3" {
  vpc_id          = module.vpc.vpc_id
  service_name    = "com.amazonaws.${var.region}.s3"
  route_table_ids = module.vpc.private_route_table_ids
}
