# 🛡️ Security Policy

## Reporting Vulnerabilities
Please report security concerns to the maintainers via GitHub Security Advisories.

## Security Best Practices
* **IAM Principle of Least Privilege:** Cloud Run service accounts should only have `roles/aiplatform.user`, `roles/spanner.databaseUser`, and `roles/storage.objectViewer`.
* **Zero Hardcoded Secrets:** All secrets managed through Google Cloud Secret Manager or environment variables.
* **CORS Protection:** Configured with strict origin controls in `api_core.py`.
