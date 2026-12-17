output "pipeline_service_account" {
  description = "Email of the service account the pipeline runs as."
  value       = google_service_account.pipeline.email
}

output "datasets" {
  description = "BigQuery dataset IDs created."
  value       = { for k, d in google_bigquery_dataset.this : k => d.id }
}

output "landing_bucket" {
  description = "Raw landing bucket, if created."
  value       = var.create_landing_bucket ? google_storage_bucket.landing[0].url : null
}
