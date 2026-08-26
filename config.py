import os

# Project & GCP Credentials
PROJECT_ID = os.environ.get("PROJECT_ID", "your-gcp-project-id")
LOCATION = os.environ.get("LOCATION", "us-central1")
BUCKET_NAME = os.environ.get("BUCKET_NAME", "ecommerce-image-search-catalog")

# Database & Cache Configurations
DB_CONN = os.environ.get(
    "DB_CONN", 
    "host=localhost port=5432 dbname=postgres user=postgres password=your_secure_password"
)

REDIS_HOST = os.environ.get("REDIS_HOST", None)
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

# Cloud Spanner Configurations (Pipeline Option 5)
SPANNER_INSTANCE_ID = os.environ.get("SPANNER_INSTANCE_ID", "ecommerce-spanner-instance")
SPANNER_DATABASE_ID = os.environ.get("SPANNER_DATABASE_ID", "catalog-db")

# Vertex AI Vector Search ScaNN Endpoint (Pipeline Option 5)
VERTEX_INDEX_ID = os.environ.get("VERTEX_INDEX_ID", "your-vertex-index-id")
VERTEX_INDEX_ENDPOINT_ID = os.environ.get(
    "VERTEX_INDEX_ENDPOINT_ID", 
    "projects/YOUR_PROJECT_NUMBER/locations/us-central1/indexEndpoints/YOUR_ENDPOINT_ID"
)

# Static & Assets Directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
