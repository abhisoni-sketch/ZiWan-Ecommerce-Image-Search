# 📐 ZiWan Visual Search & Stylist Architecture Blueprint

This document details the system design, microservice topology, vector embedding strategies, and caching patterns for **ZiWan E-Commerce Visual Search Platform**.

---

## 🏗️ High-Level System Topology (Option 5 - Enterprise Blueprint)

```
[ User Query Image ] (Mobile PDP / App)
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│               Cloud Run API Gateway (FastAPI)              │
│  - Image Validation & Sanitization                          │
│  - Bounding Box Localization (SigLIP / YOLO / Vision API)   │
└──────────────────────────────┬──────────────────────────────┘
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
┌───────────────────────────────┐   ┌───────────────────────────────┐
│ Gemini Multimodal Embeddings  │   │  Conversational Stylist Agent │
│ - Matryoshka Reduction (768d) │   │  - ADK 2.0 Reasoning Graph    │
└───────────────┬───────────────┘   └───────────────┬───────────────┘
                │                                   │
                ▼                                   ▼
┌───────────────────────────────┐   ┌───────────────────────────────┐
│ Vertex AI Vector Search ScaNN │   │  Gemini 2.5 Pro Vision Agent  │
│ - Sub-ms ANN Vector Query     │   │  - Color & Style Matching     │
└───────────────┬───────────────┘   └───────────────┬───────────────┘
                │ (Top-K SKU IDs + Distance Floats)
                ▼
┌─────────────────────────────────────────────────────────────┐
│               Metadata Hydration & Stock Filter             │
│  1. Cloud Spanner: Product Catalog & Taxonomy Hydration     │
│  2. Memorystore Redis: Real-Time Stock Availability Cache   │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
[ Ranked, Filtered, In-Stock Visual Recommendations ]
```

---

## 🧬 Matryoshka Representation Learning (MRL)

High-dimensional embeddings (e.g. 3072 dimensions) provide extreme fidelity but increase vector storage and memory overhead. **Matryoshka Embeddings** allow slicing the first $D$ dimensions ($D = 768$) while preserving $>98.5\%$ of the retrieval accuracy:

$$	ext{Embedding}_{	ext{MRL}} = rac{\mathbf{v}_{1:768}}{\|\mathbf{v}_{1:768}\|_2}$$

* **RAM Reduction:** Reduces vector RAM usage from 12.28 KB per vector to 3.07 KB per vector (75% savings).
* **Throughput Multiplier:** Increases ScaNN index traversal speed by **3.8x**.

---

## ⚡ Multi-Tier Caching Architecture

1. **L1 Image Embedding Cache (Redis):** Hashes image MD5/SHA256 checksums to bypass repeated embedding inference for popular fashion query images (99% cache hit latency: ~2ms).
2. **L2 Vector Search Result Cache (Redis):** Caches Top-K SKU lists for frequent query vectors.
3. **L3 Stock Availability Cache (Redis):** Bitmaps/Hashsets for instant in-stock checks prior to presenting results to the user.
