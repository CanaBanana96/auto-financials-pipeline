variable "project_id" {
  description = "GCP project that hosts the warehouse (the free BigQuery sandbox works)."
  type        = string
}

variable "region" {
  description = "Default region for regional resources."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery dataset location."
  type        = string
  default     = "US"
}

variable "environment" {
  description = "Deployment environment label, e.g. dev or prod."
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment must be dev or prod."
  }
}

variable "create_landing_bucket" {
  description = "Create a GCS bucket for raw JSON. Needs billing enabled, so off by default."
  type        = bool
  default     = false
}

variable "raw_retention_days" {
  description = "Days to keep raw JSON in the landing bucket."
  type        = number
  default     = 30
}
