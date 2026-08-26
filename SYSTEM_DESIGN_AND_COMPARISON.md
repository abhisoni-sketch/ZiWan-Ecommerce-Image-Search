# 📊 System Design & Technical Comparison Matrix

This document provides a comparative analysis of the **5 Visual Search Pipeline Architectures** designed for large-scale enterprise fashion e-commerce.

---

## 1. Pillar-by-Pillar Comparison

### 🔍 Pillar A: Object Detection & Cropping
* **Option 1 & 2 (Custom Vector DB):** Google Cloud Vision API `object_localization` or Gemini 2.5 Pro locates coordinates. Python Pillow crops the bounding box before embedding generation.
* **Option 3 & 4 (Managed GCP Search APIs):** Google-managed server-side bounding box detection during query execution.
* **Option 5 (Decoupled Vector Search):** Localized high-speed SigLIP/YOLO object localization with user-interactive bounding box selection.

### 🧬 Pillar B: Embeddings & Vector Dimensions
* **Option 1:** Vertex AI Multimodal Embeddings (1408 dimensions).
* **Option 2:** Gemini Embedding v2 (3072 dimensions).
* **Option 3:** Google Vision Product Search Proprietary Embeddings (2048 dimensions).
* **Option 4:** Vertex Retail Search Multimodal Embeddings (3072 dimensions).
* **Option 5:** Gemini Embedding v2 with Matryoshka Truncation (**768 dimensions**).

### ⚖️ Pillar C: Latency & Cost Profile
* **Option 1 (AlloyDB pgvector):** ~25ms query latency; fixed monthly DB cost (~$130/mo); $0 query transaction fee.
* **Option 2 (Gemini Stylist Agent):** 4–8s latency; ideal for high-intent conversational personal styling.
* **Option 3 (Vision Product Search):** ~60ms latency; serverless pricing per 1,000 queries.
* **Option 4 (Retail Search):** ~45ms latency; enterprise retail search with automated personalization graph.
* **Option 5 (Vertex ScaNN + Spanner):** **<40ms latency**; scales seamlessly to **70M+ SKUs and >100,000 QPS**.

---

## 2. Production Recommendation Rubric

| Use Case | Recommended Pipeline | Rationale |
| :--- | :--- | :--- |
| **Catalog < 5M SKUs (Cost Optimized)** | **Pipeline Option 1** (AlloyDB pgvector) | Lowest cost at moderate scale, zero per-query fees. |
| **Interactive Personal Stylist Chat** | **Pipeline Option 2** (Gemini Stylist Agent) | Deep multi-turn reasoning, outfit matching, fashion taxonomy. |
| **Tier-1 Global Enterprise (70M+ SKUs)** | **Pipeline Option 5** (ScaNN + Spanner + Redis) | Sub-40ms latency, horizontal partitioning, 99.999% SLA. |
