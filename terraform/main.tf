terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Cloud Storage Media Lake
resource "google_storage_bucket" "catalog_media" {
  name          = var.bucket_name
  location      = var.region
  force_destroy = false
  uniform_bucket_level_access = true

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }
}

# 2. Cloud Spanner Instance (Metadata & Stock Engine)
resource "google_spanner_instance" "catalog_spanner" {
  config       = "regional-${var.region}"
  display_name = "ZiWan Catalog Spanner"
  name         = var.spanner_instance_name
  processing_units = 100
}

resource "google_spanner_database" "catalog_db" {
  instance = google_spanner_instance.catalog_spanner.name
  name     = var.spanner_database_name
  ddl = [
    "CREATE TABLE Products (sku STRING(64) NOT NULL, brand STRING(128), price FLOAT64, category STRING(64), gender STRING(32), color STRING(64), pattern STRING(64), material STRING(64), image_url STRING(1024), in_stock BOOL) PRIMARY KEY (sku)"
  ]
}

# 3. Memorystore Redis Instance (Real-Time Sub-Millisecond Cache)
resource "google_redis_instance" "cache" {
  name           = "ziwan-visual-search-redis"
  tier           = "BASIC"
  memory_size_gb = 1
  region         = var.region
}

# 4. Cloud Run Backend Service
resource "google_cloud_run_v2_service" "backend" {
  name     = "ziwan-visual-search-api"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    scaling {
      min_instance_count = 0
      max_instance_count = 10
    }
    containers {
      image = "gcr.io/${var.project_id}/ziwan-visual-search-api:latest"
      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }
      env {
        name  = "PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "LOCATION"
        value = var.region
      }
    }
  }
}
