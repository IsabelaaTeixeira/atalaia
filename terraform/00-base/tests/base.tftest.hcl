# Runs with a mock provider: never reaches AWS and creates no resources.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333" }
  }
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = {
      arn = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
    }
  }
}

variables {
  monthly_limit_usd = 5
  alert_email       = "test@example.com"
  github = {
    owner         = "octocat"
    owner_id      = 123
    repository    = "atalaia"
    repository_id = 456
  }
}

run "github_only_enters_through_repository_pull_requests" {
  command = plan

  override_resource {
    target          = aws_iam_openid_connect_provider.github
    override_during = plan
    values = {
      arn = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
    }
  }

  assert {
    condition = (
      jsondecode(aws_iam_role.github_plan.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"]
      == "repo:octocat@123/atalaia@456:pull_request"
    )
    error_message = "The role must accept only pull requests from the repository, in the immutable format."
  }
}

run "state_is_protected" {
  command = plan

  assert {
    condition     = aws_s3_bucket.state.bucket == "atalaia-state-111122223333"
    error_message = "The bucket name must contain the account ID."
  }

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.state.block_public_acls,
      aws_s3_bucket_public_access_block.state.block_public_policy,
      aws_s3_bucket_public_access_block.state.ignore_public_acls,
      aws_s3_bucket_public_access_block.state.restrict_public_buckets,
    ])
    error_message = "The state bucket must not be public."
  }

  assert {
    condition     = aws_s3_bucket_versioning.state.versioning_configuration[0].status == "Enabled"
    error_message = "The state bucket must have versioning enabled."
  }
}

run "budget_warns_before_the_limit" {
  command = plan

  assert {
    condition     = length(aws_budgets_budget.monthly.notification) == 4
    error_message = "The budget must have four notifications."
  }
}

run "rejects_zero_limit" {
  command = plan

  variables {
    monthly_limit_usd = 0
  }

  expect_failures = [var.monthly_limit_usd]
}
