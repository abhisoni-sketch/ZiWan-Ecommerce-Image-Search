# 💰 FinOps & Sizing: 70M SKU Enterprise Cost Model

This document outlines the infrastructure cost and capacity sizing model for operating **ZiWan Visual Search Platform** at **70 Million Catalog Images and 30 Million Monthly Active Users (MAUs)**.

---

## 📊 Infrastructure Cost Comparison at Scale

| Component | Option 1 (AlloyDB pgvector) | Option 3 (Vision Product Search) | Option 5 (Vertex ScaNN + Spanner) |
| :--- | :--- | :--- | :--- |
| **Vector Storage (70M Vectors)** | 64 vCPU / 512 GB RAM Cluster (~$4,200/mo) | Managed Serverless Index (~$7,000/mo) | Vertex ScaNN 768-d Index (~$2,100/mo) |
| **Metadata & Hydration** | Included in AlloyDB | Separate DB required | Cloud Spanner (200 PUs: ~$600/mo) |
| **Real-Time Stock Cache** | N/A | N/A | Memorystore Redis 5GB (~$180/mo) |
| **Query Ingestion (100M queries/mo)** | $0.00 (Self-hosted compute) | ~$15,000/mo ($0.15 / 1k queries) | Gemini MRL Embeddings (~$1,200/mo) |
| **Compute Gateway (Cloud Run)** | ~$350/mo | ~$350/mo | ~$350/mo |
| **TOTAL ESTIMATED MONTHLY COST** | **~$4,550 / month** | **~$22,350 / month** | **~$4,430 / month** |

* **Key Takeaway:** Pipeline Option 5 delivers **5x lower operational cost than fully managed Vision Search** while unlocking 99.999% global availability and sub-40ms latency.
