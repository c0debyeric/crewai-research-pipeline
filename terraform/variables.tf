# Input variables for the pipeline stack.

variable "aws_region" {
  description = "AWS region to deploy into. us-east-1 has the widest Bedrock model coverage."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Name prefix for all resources (keeps them grouped/greppable)."
  type        = string
  default     = "crewai-research-pipeline"
}

variable "ecr_image_uri" {
  description = "Full ECR image URI (repo:tag or repo@digest) for the Lambda container. Set by CI after push."
  type        = string
}

variable "schedule_expression" {
  description = "EventBridge schedule for the crew run. Default: 8am UTC daily."
  type        = string
  default     = "cron(0 8 * * ? *)"
}

variable "research_topic" {
  description = "Default topic the scheduled run researches when the event carries none."
  type        = string
  default     = "the latest developments in agentic AI frameworks"
}

variable "discord_webhook_url" {
  description = "Discord webhook URL for brief delivery. Sensitive — pass via TF_VAR or a secrets backend, never commit."
  type        = string
  sensitive   = true
  default     = ""
}

variable "lambda_timeout" {
  description = "Lambda timeout in seconds. A hierarchical crew run makes many sequential LLM calls, so this is generous."
  type        = number
  default     = 600
}

variable "lambda_memory" {
  description = "Lambda memory (MB). Higher memory also raises CPU share, speeding up the many HTTP/LLM round-trips."
  type        = number
  default     = 1024
}

variable "github_repo" {
  description = "GitHub repo in 'owner/name' form, used to scope the OIDC deploy role's trust policy."
  type        = string
  default     = "c0debyeric/crewai-research-pipeline"
}
