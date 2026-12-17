terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # Local state keeps this free and simple. A team would use a remote backend:
  # backend "gcs" { bucket = "<state-bucket>"  prefix = "auto-financials" }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
