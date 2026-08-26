output "backend_url" {
  value       = google_cloud_run_v2_service.backend.uri
  description = "Public URL of the ZiWan Visual Search API Gateway"
}

output "storage_bucket" {
  value       = google_storage_bucket.catalog_media.name
  description = "Catalog Storage Bucket"
}

output "spanner_instance" {
  value       = google_spanner_instance.catalog_spanner.name
  description = "Spanner Instance ID"
}
