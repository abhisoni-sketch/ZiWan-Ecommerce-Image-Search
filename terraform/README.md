# 🏗️ Terraform Deployment Blueprint

This directory contains production-ready Terraform templates to provision the serverless GCP infrastructure for **ZiWan E-Commerce Visual Search & Stylist Platform**.

## 📦 Provisioned Resources:
1. **Google Cloud Storage (GCS)**: Catalog image lake with 30-day lifecycle auto-purging.
2. **Google Cloud Spanner**: Global, horizontally scalable metadata database.
3. **Google Cloud Memorystore Redis**: Sub-millisecond distributed cache for stock availability.
4. **Google Cloud Run v2**: Serverless container hosting with scale-to-zero capabilities.

## 🚀 Execution:
```bash
terraform init
terraform plan -var="project_id=YOUR_PROJECT_ID"
terraform apply -var="project_id=YOUR_PROJECT_ID" -auto-approve
```
