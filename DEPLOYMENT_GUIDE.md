# 🚀 Google Cloud Production Deployment Guide

Follow this guide to deploy **ZiWan E-Commerce Visual Search & Stylist Platform** on Google Cloud Platform.

---

## 📋 Prerequisites
1. Google Cloud Project with Billing Enabled.
2. Google Cloud SDK (`gcloud`) installed and authenticated:
   ```bash
   gcloud auth login
   gcloud auth application-default login
   gcloud config set project YOUR_PROJECT_ID
   ```
3. Terraform `>= 1.5.0` (Optional for IaC provisioning).

---

## 🛠️ Method 1: 1-Click Automated Script (`deploy_gcp.sh`)

```bash
chmod +x deploy_gcp.sh
./deploy_gcp.sh
```

---

## 🏗️ Method 2: Terraform Infrastructure as Code

```bash
cd terraform
terraform init
terraform plan -var="project_id=YOUR_PROJECT_ID"
terraform apply -var="project_id=YOUR_PROJECT_ID" -auto-approve
```

---

## 🐳 Method 3: Local Docker Compose

```bash
docker-compose up --build
```
* Backend API: `http://localhost:8000/docs`
* Streamlit Studio: `http://localhost:8501`
