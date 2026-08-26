variable "project_id" {
  type        = string
  description = "Target Google Cloud Project ID"
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "GCP Region for Deployment"
}

variable "bucket_name" {
  type        = string
  default     = "ziwan-visual-search-catalog"
  description = "GCS Bucket Name for Catalog Photography"
}

variable "spanner_instance_name" {
  type        = string
  default     = "ecommerce-spanner-instance"
  description = "Cloud Spanner Instance Name"
}

variable "spanner_database_name" {
  type        = string
  default     = "catalog-db"
  description = "Cloud Spanner Database Name"
}
