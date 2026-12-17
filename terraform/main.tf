locals {
  labels = {
    project     = "auto-financials"
    environment = var.environment
    managed_by  = "terraform"
  }
  datasets = {
    raw       = "Raw SEC XBRL facts, loaded by the Python load step"
    analytics = "dbt staging, intermediate and mart models"
  }
}

resource "google_project_service" "apis" {
  for_each           = toset(["bigquery.googleapis.com", "iam.googleapis.com"])
  service            = each.value
  disable_on_destroy = false
}

resource "google_bigquery_dataset" "this" {
  for_each    = local.datasets
  dataset_id  = each.key
  description = each.value
  location    = var.bq_location
  labels      = local.labels

  depends_on = [google_project_service.apis]
}

# Identity the pipeline (Airflow / CI) runs as. Least privilege: it can edit
# tables in its two datasets and run query jobs, nothing else in the project.
resource "google_service_account" "pipeline" {
  account_id   = "auto-financials-${var.environment}"
  display_name = "Auto financials pipeline (${var.environment})"

  depends_on = [google_project_service.apis]
}

resource "google_bigquery_dataset_iam_member" "pipeline_editor" {
  for_each   = google_bigquery_dataset.this
  dataset_id = each.value.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_project_iam_member" "pipeline_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pipeline.email}"
}

# Optional raw landing zone (needs billing). Old raw files expire automatically.
resource "google_storage_bucket" "landing" {
  count                       = var.create_landing_bucket ? 1 : 0
  name                        = "${var.project_id}-auto-financials-raw-${var.environment}"
  location                    = var.bq_location
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels                      = local.labels

  lifecycle_rule {
    condition {
      age = var.raw_retention_days
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_storage_bucket_iam_member" "pipeline_landing_writer" {
  count  = var.create_landing_bucket ? 1 : 0
  bucket = google_storage_bucket.landing[0].name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}
