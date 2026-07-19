# Terraform for the CrewAI research pipeline.
#
# WHY this stack: the resume line claims "100% Terraform-managed, GitHub OIDC,
# scheduled Lambda, delivery to Discord." This file provisions exactly that:
#   - a container-image Lambda (CrewAI + deps are too big for a zip layer)
#   - an EventBridge schedule that invokes it on a cron
#   - a least-privilege execution role that can only invoke the Bedrock models
#     it needs and write its own logs
#   - a GitHub OIDC provider + deploy role so CI assumes a role instead of
#     storing long-lived AWS keys as secrets
#
# Version constraints use >= at the current major (Eric's convention) so minor
# provider fixes flow in without a pin bump, but a major (breaking) upgrade is
# still an explicit decision.

terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  # Bedrock model ARNs the Lambda is allowed to invoke. Scoped to the exact
  # inference profiles the crew uses (Sonnet 4 + Haiku 4.5) plus the underlying
  # foundation models — cross-region inference profiles fan out to region copies,
  # so the role must also allow the foundation-model ARNs they resolve to.
  bedrock_model_arns = [
    "arn:aws:bedrock:*::foundation-model/anthropic.claude-sonnet-4-20250514-v1:0",
    "arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-4-5-20251001-v1:0",
    "arn:aws:bedrock:*:${data.aws_caller_identity.current.account_id}:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    "arn:aws:bedrock:*:${data.aws_caller_identity.current.account_id}:inference-profile/us.anthropic.claude-haiku-4-5-20251001-v1:0",
  ]
}
