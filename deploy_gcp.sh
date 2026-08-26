#!/bin/bash
set -e

# ==============================================================================
# ZiWan - E-Commerce Visual Search & Stylist Agent Platform
# 1-Click Google Cloud Run & Vertex AI Automated Deployment Script
# ==============================================================================

echo "======================================================================"
echo "🚀 Deploying ZiWan Visual Search & Stylist Platform to Google Cloud..."
echo "======================================================================"

if [ -z "$PROJECT_ID" ]; then
    PROJECT_ID=$(gcloud config get-value project)
fi

REGION="us-central1"
SERVICE_NAME_BACKEND="ziwan-visual-search-api"
SERVICE_NAME_FRONTEND="ziwan-visual-search-studio"

echo "📌 Target GCP Project : $PROJECT_ID"
echo "📌 Target Region      : $REGION"

# Enable required Google Cloud APIs
echo "🔧 Enabling GCP APIs..."
gcloud services enable \
    run.googleapis.com \
    aiplatform.googleapis.com \
    vision.googleapis.com \
    spanner.googleapis.com \
    redis.googleapis.com \
    artifactregistry.googleapis.com \
    cloudbuild.googleapis.com \
    --project="$PROJECT_ID"

# Build and Deploy Backend API
echo "📦 Building and Deploying Backend API to Cloud Run..."
gcloud run deploy "$SERVICE_NAME_BACKEND" \
    --source . \
    --region="$REGION" \
    --allow-unauthenticated \
    --set-env-vars="PROJECT_ID=$PROJECT_ID,LOCATION=$REGION" \
    --memory=2Gi \
    --cpu=2 \
    --project="$PROJECT_ID"

BACKEND_URL=$(gcloud run services describe "$SERVICE_NAME_BACKEND" --platform managed --region "$REGION" --format 'value(status.url)' --project="$PROJECT_ID")
echo "✅ Backend API deployed at: $BACKEND_URL"

# Build and Deploy Frontend Studio
echo "📦 Building and Deploying Streamlit Studio to Cloud Run..."
gcloud run deploy "$SERVICE_NAME_FRONTEND" \
    --source . \
    --region="$REGION" \
    --allow-unauthenticated \
    --set-env-vars="PROJECT_ID=$PROJECT_ID,API_URL=$BACKEND_URL" \
    --memory=2Gi \
    --cpu=2 \
    --project="$PROJECT_ID"

FRONTEND_URL=$(gcloud run services describe "$SERVICE_NAME_FRONTEND" --platform managed --region "$REGION" --format 'value(status.url)' --project="$PROJECT_ID")
echo "======================================================================"
echo "🎉 DEPLOYMENT COMPLETE!"
echo "👉 Web Studio : $FRONTEND_URL"
echo "👉 REST API   : $BACKEND_URL/docs"
echo "======================================================================"
