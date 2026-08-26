# 🔌 REST API Reference & OpenAPI Specifications

Base URL: `http://localhost:8000` or `https://<YOUR-CLOUD-RUN-URL>`

---

### 1. Health Check
* **Endpoint:** `GET /health`
* **Response:**
```json
{
  "status": "healthy",
  "version": "2.0.0",
  "spanner_connected": true,
  "redis_connected": true
}
```

---

### 2. Detect & Crop Apparel Items
* **Endpoint:** `POST /api/vision/detect-and-crop`
* **Request:**
```json
{
  "image_base64": "<base64_encoded_jpeg>"
}
```
* **Response:**
```json
{
  "detected_items": [
    {
      "box_id": "box_0",
      "label": "Denim Jacket",
      "confidence": 0.96,
      "bounding_poly": [0.12, 0.15, 0.75, 0.85],
      "cropped_image_base64": "<base64_crop>"
    }
  ]
}
```

---

### 3. Visual Search (Multi-Pipeline)
* **Endpoint:** `POST /api/search/visual`
* **Request:**
```json
{
  "image_base64": "<base64_crop>",
  "pipeline_option": "option_5",
  "category": "Jackets",
  "top_k": 10,
  "min_similarity": 0.70
}
```
* **Response:**
```json
{
  "pipeline_used": "option_5_scann_spanner",
  "latency_ms": 34.2,
  "results": [
    {
      "sku": "SKU_FSH_1001",
      "brand": "Roadster",
      "price": 49.99,
      "category": "Jackets",
      "similarity_score": 0.942,
      "image_url": "https://storage.googleapis.com/.../denim.jpg",
      "in_stock": true
    }
  ]
}
```

---

### 4. Personal Stylist Conversational Chat
* **Endpoint:** `POST /api/stylist/chat`
* **Request:**
```json
{
  "session_id": "session_abc123",
  "user_message": "What shoes and pants should I wear with this denim jacket?",
  "image_base64": "<optional_base64>"
}
```
* **Response:**
```json
{
  "stylist_response": "For a timeless urban casual look, pair this vintage washed denim jacket with slim-fit beige chinos and clean white low-top leather sneakers.",
  "recommended_products": [
    {"sku": "SKU_FSH_1004", "title": "Classic White Sneakers", "price": 75.00},
    {"sku": "SKU_FSH_1005", "title": "Slim-Fit Chino Trousers", "price": 34.99}
  ]
}
```
