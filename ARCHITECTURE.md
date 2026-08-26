# 📐 ZiWan Visual Search & Stylist Architecture Blueprint

This document details the system design, microservice topology, vector embedding strategies, and caching patterns for **ZiWan E-Commerce Visual Search Platform**.

---

## 🏗️ High-Level System Topology (Option 5 - Enterprise Blueprint)

```mermaid
flowchart TD
    User["User Query Image (Mobile PDP / App)"] --> Gateway["Cloud Run API Gateway (FastAPI)"]
    
    subgraph GatewayServices["API Gateway Services"]
        Gateway --> Val["Image Validation & Normalization"]
        Val --> Detect["Bounding Box Localization (SigLIP / YOLO / Vision API)"]
        Detect --> Crop["Application-Side Cropping"]
    end

    Crop --> Embed["Gemini Multimodal Embeddings (MRL 768-d Sliced)"]
    Crop -.-> Stylist["Personal Stylist Agent (Gemini 2.5 Pro - ADK 2.0)"]

    subgraph SearchCore["Vertex AI Vector Search Engine"]
        Embed --> ScaNN["ScaNN Vector Index Endpoint (<6ms ANN Query)"]
    end

    subgraph HydrationTier["Metadata Hydration & Stock Validation"]
        ScaNN -->|Top-K SKU IDs + Distance Floats| Spanner[("Cloud Spanner (Global Metadata Hydration - <4ms)")]
        Spanner --> Redis[("Memorystore Redis (Sub-ms Stock Availability Cache)")]
    end

    Redis --> FinalOut["Ranked, Filtered, In-Stock Visual Recommendations (<40ms End-to-End)"]
```

---

## 🧬 Matryoshka Representation Learning (MRL)

High-dimensional embeddings (e.g. 3072 dimensions) provide extreme fidelity but increase vector storage and memory overhead. **Matryoshka Embeddings** allow slicing the first $D$ dimensions ($D = 768$) while preserving $>98.5\%$ of the retrieval accuracy:

$$\text{Embedding}_{\text{MRL}} = \frac{\mathbf{v}_{1:768}}{\|\mathbf{v}_{1:768}\|_2}$$

* **RAM Reduction:** Reduces vector RAM usage from 12.28 KB per vector to 3.07 KB per vector (75% savings).
* **Throughput Multiplier:** Increases ScaNN index traversal speed by **3.8x**.

---

## ⚡ Multi-Tier Caching Architecture

1. **L1 Image Embedding Cache (Redis):** Hashes image MD5/SHA256 checksums to bypass repeated embedding inference for popular fashion query images (99% cache hit latency: ~2ms).
2. **L2 Vector Search Result Cache (Redis):** Caches Top-K SKU lists for frequent query vectors.
3. **L3 Stock Availability Cache (Redis):** Bitmaps/Hashsets for instant in-stock checks prior to presenting results to the user.
