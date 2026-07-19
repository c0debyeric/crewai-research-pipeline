# Lambda function, execution role, ECR repo, and EventBridge schedule.

# --- ECR repository for the container image ---------------------------------
# WHY container image not zip: CrewAI + litellm + boto3 pull in far more than
# the 250 MB unzipped Lambda layer limit. A container image (up to 10 GB) is the
# clean way to ship it.
resource "aws_ecr_repository" "app" {
  name                 = var.project_name
  image_tag_mutability = "MUTABLE"
  force_delete         = true # dev convenience; safe because images are rebuilt from source in CI

  image_scanning_configuration {
    scan_on_push = true # catch CVEs in the base image on every push
  }
}

# --- Lambda execution role --------------------------------------------------
data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.project_name}-lambda"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

# Least privilege: only Bedrock invoke on the specific models + own log group.
data "aws_iam_policy_document" "lambda_perms" {
  statement {
    sid = "InvokeBedrockModels"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = local.bedrock_model_arns
  }

  statement {
    sid = "WriteOwnLogs"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    # Scope to this function's log group only, not account-wide logs:*.
    resources = ["arn:aws:logs:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:log-group:/aws/lambda/${var.project_name}*"]
  }
}

resource "aws_iam_role_policy" "lambda" {
  name   = "${var.project_name}-lambda-perms"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda_perms.json
}

# --- The Lambda function ----------------------------------------------------
resource "aws_lambda_function" "crew" {
  function_name = var.project_name
  role          = aws_iam_role.lambda.arn
  package_type  = "Image"
  image_uri     = var.ecr_image_uri
  timeout       = var.lambda_timeout
  memory_size   = var.lambda_memory
  architectures = ["x86_64"]

  environment {
    variables = {
      TOPIC               = var.research_topic
      DISCORD_WEBHOOK_URL = var.discord_webhook_url
      # AWS_REGION is reserved/auto-injected by Lambda; do not set it here.
    }
  }
}

# Explicit log group so retention is managed (Lambda's auto-created group never expires).
resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.project_name}"
  retention_in_days = 30
}

# --- EventBridge schedule ---------------------------------------------------
resource "aws_cloudwatch_event_rule" "schedule" {
  name                = "${var.project_name}-schedule"
  description         = "Fires the CrewAI research crew on a cron"
  schedule_expression = var.schedule_expression
}

resource "aws_cloudwatch_event_target" "lambda" {
  rule = aws_cloudwatch_event_rule.schedule.name
  arn  = aws_lambda_function.crew.arn
  # Empty input {} => handler falls back to the TOPIC env var. Override here to
  # schedule a fixed topic without redeploying code.
  input = jsonencode({})
}

# Allow EventBridge to invoke the function (Lambda denies by default).
resource "aws_lambda_permission" "events" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.crew.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.schedule.arn
}
