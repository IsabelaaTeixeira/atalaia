output "state_bucket" {
  description = "Bucket used as the backend by the other layers."
  value       = aws_s3_bucket.state.bucket
}

output "github_plan_role" {
  description = "Value for the AWS_PLAN_ROLE variable on GitHub."
  value       = aws_iam_role.github_plan.arn
}
