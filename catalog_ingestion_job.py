import os
import io
import json
import base64
import requests
import google.auth
from google.auth.transport.requests import Request
from google import genai
from google.genai import types
from google.cloud import storage
import psycopg2

PROJECT_ID = os.environ.get("PROJECT_ID", "your-gcp-project-id")
LOCATION = "us-central1"
BUCKET_NAME = os.environ.get("BUCKET_NAME", "ecommerce-image-search-catalog")
DB_CONN = os.environ.get("DB_CONN", "host=localhost port=5432 dbname=postgres user=postgres password=your_secure_password")

# Initialize Client
client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
# storage_client = storage.Client()

def get_access_token():
    credentials, project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(Request())
    return credentials.token

def get_image_embedding(image_bytes: bytes, access_token: str) -> list:
    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
    url = f"https://{LOCATION}-aiplatform.googleapis.com/v1/projects/{PROJECT_ID}/locations/{LOCATION}/publishers/google/models/multimodalembedding:predict"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    payload = {
        "instances": [
            {
                "image": {
                    "bytesBase64Encoded": image_base64
                }
            }
        ]
    }
    response = requests.post(url, headers=headers, json=payload)
    if response.status_code != 200:
        raise Exception(f"Embedding API failed: {response.text}")
    prediction = response.json()["predictions"][0]
    return prediction["imageEmbedding"]

def enrich_image_metadata(image_bytes: bytes) -> dict:
    prompt = """
    Analyze this apparel image. Return ONLY a structured JSON with keys:
    brand, price, category (one of: Topwear, Bottomwear, Dress, Footwear, Accessories), gender, color, pattern, material.
    Provide a realistic brand name and price in INR (e.g. 1999) if not visible.
    """
    response = client.models.generate_content(
        model="gemini-3.1-pro-preview",
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
            prompt
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2
        )
    )
    try:
        data = json.loads(response.text)
        if isinstance(data, list):
            if len(data) > 0:
                data = data[0]
            else:
                data = {}
        if isinstance(data, dict):
            return data
        return {}
    except Exception as e:
        print("Failed to parse Gemini metadata response:", e)
        return {}

def ingest_catalog():
    print(f"Connecting to database to check existing catalog items...")
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
    except Exception as e:
        print("Database connection failed. Is the AlloyDB Auth Proxy running? Error:", e)
        return
    
    # Retrieve existing GCS URIs in DB
    cursor.execute("SELECT gcs_uri FROM product_catalog;")
    indexed_uris = {row[0] for row in cursor.fetchall()}
    
    print(f"Scanning GCS Bucket: {BUCKET_NAME} for raw images using GCS REST API...")
    import urllib.parse
    
    # 1. Fetch GCP Access Token
    try:
        access_token = get_access_token()
    except Exception as e:
        print("Failed to acquire GCP access token:", e)
        cursor.close()
        conn.close()
        return

    # 2. List GCS objects using REST API
    headers = {"Authorization": f"Bearer {access_token}"}
    url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET_NAME}/o"
    params = {
        "prefix": "raw_images/",
        "maxResults": 1000
    }
    
    try:
        resp = requests.get(url, headers=headers, params=params)
        if resp.status_code != 200:
            raise Exception(f"GCS API returned status {resp.status_code}: {resp.text}")
        gcs_items = resp.json().get("items", [])
    except Exception as e:
        print("Failed to list GCS bucket objects via REST API:", e)
        cursor.close()
        conn.close()
        return

    images_to_process = []
    for item in gcs_items:
        name = item.get("name", "")
        if not name:
            continue
        # Filter files ending in images, ignoring folders and metadata
        if name.lower().endswith(('.jpg', '.jpeg', '.png')) and "__MACOSX" not in name:
            gcs_uri = f"gs://{BUCKET_NAME}/{name}"
            if gcs_uri not in indexed_uris:
                images_to_process.append(name)
                
    if not images_to_process:
        print("No new catalog images to ingest.")
        cursor.close()
        conn.close()
        return

    print(f"Found {len(images_to_process)} new images to process.")
    
    # Cache to store resolved metadata per folder prefix to prevent duplicate calls and hallucinations
    folder_metadata_cache = {}
    
    for idx, blob_name in enumerate(images_to_process):
        gcs_uri = f"gs://{BUCKET_NAME}/{blob_name}"
        
        # Compute unique SKU combining parent directory name and filename to prevent duplicates
        parts = blob_name.split("/")
        folder = None
        if len(parts) >= 2:
            folder = parts[-2]
            filename_clean = parts[-1].split(".")[0]
            sku = f"{folder}_{filename_clean}".upper()
        else:
            sku = parts[-1].split(".")[0].upper()
            
        print(f"[{idx+1}/{len(images_to_process)}] Processing GCS file: {gcs_uri} (SKU: {sku})...")
        
        try:
            # Download file bytes via GCS media download REST API
            encoded_name = urllib.parse.quote(blob_name, safe="")
            download_url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET_NAME}/o/{encoded_name}?alt=media"
            
            img_resp = requests.get(download_url, headers=headers)
            if img_resp.status_code != 200:
                raise Exception(f"GCS download API returned status {img_resp.status_code}: {img_resp.text}")
            image_bytes = img_resp.content
            
            # 1. Extract embedding vector
            print("  Generating vector embedding...")
            vector = get_image_embedding(image_bytes, access_token)
            
            # 2. Extract or reuse metadata tags
            meta = None
            if folder:
                # First check local run cache
                if folder in folder_metadata_cache:
                    print(f"  Reusing cached metadata for folder '{folder}'...")
                    meta = folder_metadata_cache[folder]
                else:
                    # Query DB to see if any sibling views of this folder/SKU are already indexed
                    cursor.execute("""
                        SELECT brand, price, category, gender, color, pattern, material
                        FROM product_catalog
                        WHERE sku LIKE %s
                        LIMIT 1;
                    """, (f"{folder}_%",))
                    db_row = cursor.fetchone()
                    if db_row:
                        print(f"  Found existing sibling view in DB for folder '{folder}'. Inheriting metadata...")
                        meta = {
                            "brand": db_row[0],
                            "price": float(db_row[1]),
                            "category": db_row[2],
                            "gender": db_row[3],
                            "color": db_row[4],
                            "pattern": db_row[5],
                            "material": db_row[6]
                        }
                        folder_metadata_cache[folder] = meta
            
            if not meta:
                print("  Extracting metadata tags via Gemini API...")
                meta = enrich_image_metadata(image_bytes)
                if folder:
                    folder_metadata_cache[folder] = meta
            
            # 3. Store in Postgres
            print("  Inserting metadata and vector into database...")
            cursor.execute("""
                INSERT INTO product_catalog (sku, gcs_uri, brand, price, category, gender, color, pattern, material, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (sku) DO UPDATE SET
                    gcs_uri = EXCLUDED.gcs_uri,
                    brand = EXCLUDED.brand,
                    price = EXCLUDED.price,
                    category = EXCLUDED.category,
                    gender = EXCLUDED.gender,
                    color = EXCLUDED.color,
                    pattern = EXCLUDED.pattern,
                    material = EXCLUDED.material,
                    embedding = EXCLUDED.embedding;
            """, (
                sku,
                gcs_uri,
                meta.get("brand", "Generic"),
                meta.get("price", 999),
                meta.get("category", "Apparel"),
                meta.get("gender", "Unisex"),
                meta.get("color", "Multi"),
                meta.get("pattern", "Solid"),
                meta.get("material", "Cotton"),
                vector
            ))
            conn.commit()
            print("  Successfully indexed!")
            
        except Exception as e:
            conn.rollback()
            print(f"  Error processing image {gcs_uri}:", e)
            
        # Throttling delay to prevent hitting Gemini rate limits (ResourceExhausted 429)
        import time
        time.sleep(1.0)
            
    cursor.close()
    conn.close()
    print("Catalog ingestion completed successfully!")

    # Automatically clear the semantic query cache and Redis query cache on successful ingestion
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
        print("Clearing semantic query cache due to catalog update...")
        cursor.execute("TRUNCATE TABLE semantic_query_cache;")
        conn.commit()
        cursor.close()
        conn.close()
        print("Semantic query cache cleared successfully!")
    except Exception as cache_ex:
        print("Failed to clear semantic cache during ingestion:", cache_ex)
        
    try:
        import redis
        redis_host = os.environ.get("REDIS_HOST", "127.0.0.1")
        redis_port = int(os.environ.get("REDIS_PORT", 6379))
        r_client = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
        print("Clearing Redis query cache due to catalog update...")
        keys = r_client.keys("cache:query:*")
        if keys:
            r_client.delete(*keys)
            print(f"Cleared {len(keys)} Redis cache keys successfully!")
        else:
            print("No Redis cache keys to clear.")
    except Exception as redis_ex:
        print("Failed to clear Redis cache during ingestion:", redis_ex)

if __name__ == "__main__":
    ingest_catalog()
