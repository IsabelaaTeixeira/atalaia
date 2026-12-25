# GitHub Actions exchanges a temporary token for AWS credentials.
# No access key is stored on GitHub.
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

locals {
  # Repositories created since mid-2026 use the immutable format:
  # repo:OWNER@ID/REPOSITORY@ID:context
  github_sub = format(
    "repo:%s@%d/%s@%d",
    var.github.owner, var.github.owner_id,
    var.github.repository, var.github.repository_id,
  )
}

# Read-only role, used to compute the plan in pull requests.
resource "aws_iam_role" "github_plan" {
  name                 = "${var.project}-github-plan"
  description          = "Read access for terraform plan in pull requests"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${local.github_sub}:pull_request"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "github_plan_read" {
  role       = aws_iam_role.github_plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

# The plan does not need to read secret values.
resource "aws_iam_role_policy" "github_plan_no_secrets" {
  name = "deny-secret-reads"
  role = aws_iam_role.github_plan.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid    = "DenySecrets"
      Effect = "Deny"
      Action = [
        "secretsmanager:GetSecretValue",
        "secretsmanager:BatchGetSecretValue",
        "ssm:GetParameter",
        "ssm:GetParameters",
        "ssm:GetParametersByPath",
        "ssm:GetParameterHistory",
      ]
      Resource = "*"
    }]
  })
}
