# ✅ Production Readiness Checklist

Before deploying **ZiWan Visual Search Platform** into customer production environments, verify the following:

- [x] **Zero Customer Leaks:** All client names, internal passwords, and proprietary SKUs sanitized.
- [x] **Environment Parameterization:** Database connection strings, GCP Project IDs, and Spanner instances loaded via environment variables.
- [x] **Scale-to-Zero Cloud Run:** Backend and Frontend configured with auto-scaling (min 0, max 20 instances).
- [x] **Redis Health Check & Fallback:** API gracefully falls back if Redis cache is temporarily unavailable.
- [x] **Matryoshka Dimension Validation:** Verification that embedding dimensions match target index schema (768 vs 1408 vs 3072).
- [x] **Spanner Schema Primary Keys:** Verified indexing on `sku` and `category`.
- [x] **Dead-Letter Queue (DLQ):** Configured on catalog ingestion Pub/Sub queues.
