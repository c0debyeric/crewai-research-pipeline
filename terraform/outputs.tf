# Stack outputs — the handles CI and humans need after apply.

output "lambda_function_name" {
  description = "Name of the deployed Lambda function (for CI code updates)."
  value       = aws_lambda_function.crew.function_name
}

output "ecr_repository_url" {
  description = "ECR repo URL to tag/push the container image to."
  value       = aws_ecr_repository.app.repository_url
}

output "github_deploy_role_arn" {
  description = "ARN CI assumes via OIDC. Put this in the GitHub repo as a variable (not a secret)."
  value       = aws_iam_role.github_deploy.arn
}

output "schedule_expression" {
  description = "Active EventBridge schedule for the crew run."
  value       = aws_cloudwatch_event_rule.schedule.schedule_expression
}
