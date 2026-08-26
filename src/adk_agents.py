import base64
import json
import os
import time
import requests
import psycopg2
import google.auth
from google.auth.transport.requests import Request
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from google.adk.workflow import node
from google.cloud import vision
from google import genai
from google.genai import types

# Configurations
PROJECT_ID = os.environ.get("PROJECT_ID", "your-gcp-project-id")
LOCATION = "us-central1"
DB_CONN = os.environ.get("DB_CONN", "host=localhost port=5432 dbname=postgres user=postgres password=your_secure_password")
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# Spanner & Vertex configurations
SPANNER_INSTANCE_ID = os.environ.get("SPANNER_INSTANCE_ID", "ecommerce-spanner-instance")
SPANNER_DATABASE_ID = os.environ.get("SPANNER_DATABASE_ID", "catalog-db")
VERTEX_INDEX_ENDPOINT_ID = os.environ.get("VERTEX_INDEX_ENDPOINT_ID", "projects/YOUR_PROJECT_NUMBER/locations/us-central1/indexEndpoints/YOUR_ENDPOINT_ID")

try:
    from google.cloud import spanner
    spanner_client = spanner.Client(project=PROJECT_ID)
    spanner_instance = spanner_client.instance(SPANNER_INSTANCE_ID)
    spanner_db = spanner_instance.database(SPANNER_DATABASE_ID)
    SPANNER_AVAILABLE = True
    print("Spanner initialized successfully inside agents.")
except Exception as sp_err:
    print("Spanner failed to initialize inside agents:", sp_err)
    spanner_db = None
    SPANNER_AVAILABLE = False


import redis
REDIS_HOST = os.environ.get("REDIS_HOST")
REDIS_PORT = int(os.environ.get("REDIS_PORT", 6379))

redis_client = None
if REDIS_HOST:
    try:
        redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True, socket_connect_timeout=2)
        redis_client.ping()
        print(f"Connected to Redis cache at {REDIS_HOST}:{REDIS_PORT} inside agents")
    except Exception as e:
        print(f"Redis connection failed inside agents: {e}")
        redis_client = None

# Initialize clients
try:
    vision_client = vision.ImageAnnotatorClient()
except Exception:
    vision_client = None

try:
    client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
except Exception as e:
    print("Failed to initialize native Gemini Client in agents:", e)
    client = None

# --- Helper functions ---

def get_access_token():
    credentials, project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(Request())
    return credentials.token

def get_gcs_url(gcs_uri: str) -> str:
    if gcs_uri.startswith("gs://"):
        parts = gcs_uri[5:].split("/", 1)
        if len(parts) == 2:
            bucket_name, blob_name = parts
            return f"https://storage.googleapis.com/{bucket_name}/{blob_name}"
    return gcs_uri

def search_vector_in_db(query_vector: list, category: Optional[str] = None, top_k: int = 10, pipeline_option: str = "option_1") -> list:
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
        
        table_name = "product_catalog_v2" if pipeline_option in ["option_2", "option_4"] else "product_catalog"
        
        # Retrieve a larger limit to ensure we get enough candidates after deduplication
        fetch_limit = top_k * 3
        
        if category:
            query = f"""
                SELECT sku, gcs_uri, brand, price, category, gender, color, pattern, material,
                       (1 - (embedding <=> %s::vector)) as similarity_score
                FROM {table_name}
                WHERE category = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
            """
            cursor.execute(query, (query_vector, category, query_vector, fetch_limit))
        else:
            query = f"""
                SELECT sku, gcs_uri, brand, price, category, gender, color, pattern, material,
                       (1 - (embedding <=> %s::vector)) as similarity_score
                FROM {table_name}
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
            """
            cursor.execute(query, (query_vector, query_vector, fetch_limit))
            
        rows = cursor.fetchall()
        results = []
        seen_sku_bases = set()
        
        for row in rows:
            sku = row[0]
            sku_base = sku.split("_")[0] if "_" in sku else sku
            
            if sku_base in seen_sku_bases:
                continue
                
            seen_sku_bases.add(sku_base)
            results.append({
                "sku": sku,
                "similarity_score": float(row[9]),
                "image_url": get_gcs_url(row[1]),
                "catalog_metadata": {
                    "brand": row[2],
                    "price": float(row[3]),
                    "category": row[4],
                    "gender": row[5],
                    "color": row[6],
                    "pattern": row[7],
                    "material": row[8]
                }
            })
            if len(results) >= top_k:
                break
                
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        print("Database query failed:", e)
        return []

# --- Pydantic Schemas ---

class SearchFilters(BaseModel):
    category: Optional[str] = Field(None, description="Target product category. Must be exactly one of: Topwear (shirts, t-shirts, tops, kurtas, jackets), Bottomwear (jeans, trousers, pants, shorts, skirts), Dress (dresses, sarees, lehengas), Footwear (shoes, sandals, heels, sneakers, flats, boots, slippers), Accessories (handbags, bags, backpacks, belts).")
    color: Optional[str] = Field(None, description="Target color (e.g. blue, red, black)")
    brand: Optional[str] = Field(None, description="Target brand name")
    max_price: Optional[float] = Field(None, description="Maximum price limit in INR")
    gender: Optional[str] = Field(None, description="Target gender (e.g. Men, Women, Unisex)")

class CostParams(BaseModel):
    daily_searches: int = Field(1000, description="Estimated daily visual searches")
    monthly_ingestions: int = Field(5000, description="Estimated monthly catalog updates/ingestions")
    region: str = Field("asia-south1 (Mumbai)", description="Target deployment region: 'asia-south1 (Mumbai)', 'us-central1 (Iowa)', 'europe-west3 (Frankfurt)', 'asia-east1 (Taiwan)'")
    discount_pct: int = Field(0, description="Unified percentage discount applied (0 to 100)")

class IntentResult(BaseModel):
    intent: str = Field(..., description="Must be one of: SEARCH, ADMIN_INGEST, ADMIN_STATS, COST, CHAT, MORE_IMAGES")
    filters: SearchFilters = Field(..., description="Parsed search filtering constraints")
    cost_params: Optional[CostParams] = Field(None, description="Parameters parsed for the cost modeling intent")
    selected_item_description: Optional[str] = Field(None, description="If they are selecting, purchasing, or asking for more images/angles of a specific product from previous recommendations (e.g. 'second dress', 'Petal & Pup dress', 'the heels', 'this sandal'), extract that text description here.")
    resolved_query_text: Optional[str] = Field(None, description="If the user message is a context-dependent confirmation (like 'yes', 'sure', 'do it') referring to a search proposed by the assistant in history, resolve and write the descriptive search keywords here (e.g. 'Minimalist Tan Leather Slides, Woven Straw Tote'). Otherwise leave null.")
    reasoning: str = Field(..., description="Chain of thought reasoning for selecting this intent")


# --- ADK Nodes ---

@node
async def intent_classifier_node(node_input: Any) -> dict:
    """
    Classifies user intent and extracts filter criteria using structured schema.
    Uses hybrid pre-routing for admin tasks and few-shot examples for shopper queries.
    """
    global client
    if client is None:
        client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
        
    t0 = time.time()
    if hasattr(node_input, 'parts'):
        node_input = json.loads(node_input.parts[0].text)
        
    user_message = node_input.get("user_message", "")
    has_image = node_input.get("image_base64") is not None
    chat_history = node_input.get("chat_history", [])
    
    # 1. Deterministic Hybrid Pre-Routing
    msg_clean = user_message.strip().lower()
    if msg_clean in ["start ingestion", "run ingestion", "sync catalog", "ingest catalog"]:
        print("Pre-routing detected ADMIN_INGEST command.")
        node_input["intent"] = "ADMIN_INGEST"
        node_input["filters"] = {}
        node_input["reasoning"] = "Deterministic pre-routing rule."
        return node_input
        
    if msg_clean in ["stats", "get stats", "index stats", "database stats"]:
        print("Pre-routing detected ADMIN_STATS command.")
        node_input["intent"] = "ADMIN_STATS"
        node_input["filters"] = {}
        node_input["reasoning"] = "Deterministic pre-routing rule."
        return node_input
        
    # 2. Context-Aware LLM Routing
    # Format the recent 3 turns of chat history for context
    recent_history = []
    for msg in chat_history[-3:]:
        role = "User" if msg.get("role") == "user" else "Assistant"
        recent_history.append(f"{role}: {msg.get('text', '')}")
    history_context = "\n".join(recent_history)
    
    prompt = f"""
    Analyze the user's shopping request and determine their intent.
    Recent chat history context:
    {history_context}

    Current message is: "{user_message}"
    User has uploaded an image: {has_image}

    Classify the intent into one of these categories:
    - SEARCH: If they want to search the clothing/apparel catalog (e.g., "Find shirts like this", "Show me blue pants", "Show me dresses under 1500"), or if they are asking about the availability of recommended accessories, coordinates, or footwear (e.g. "do you have any sandals to go along?", "do you have any products that you recommended above?", "search for these bags", "do you carry these shoes?"), or if they are confirming/selecting which item from the photo to search for (e.g., "find these sandals", "search the first one", "yes, do you have them?").
    - ADMIN_INGEST: If they explicitly ask to index files, run ingestion, or sync catalog images (e.g., "start ingestion", "index new images").
    - ADMIN_STATS: If they ask for index stats, catalog count, database counts (e.g., "how many images are indexed?", "get database stats").
    - COST: If they ask about pipeline, cloud run, AlloyDB, or API hosting cost estimation (e.g., "what is the monthly cost for 2000 searches?", "estimate API costs").
    - MORE_IMAGES: If they are explicitly asking to see more images, additional pictures, other views, or different angles/photos of a recommended product they are interested in (e.g. "show me more pics of the sandal", "can I see other angles of this?", "show more images of this dress").
    - CHAT: If it's a general greeting, styled fashion query, styling question, or if they are expressing a desire to buy/purchase/checkout with a specific recommended product from the chat context (e.g. "I want to purchase the second dress", "add Petal & Pup to cart"). Crucial: Only classify as CHAT for purchase/checkout if the assistant has already recommended specific products with SKUs in the previous message. If they are asking to buy or find an uploaded image/item but no products have been recommended yet, classify as SEARCH.

    Extract relevant filters (category, color, brand, max_price, gender).
    Category Filter Rule: If the user has uploaded an image (has_image is True), ONLY extract a category filter (such as Topwear, Bottomwear, Dress, Footwear, Accessories) if the user explicitly mentions the category in their current message text (e.g. 'do you have this dress?' -> category='Dress', 'do you carry these shoes?' -> category='Footwear'). If the current user message is generic (like 'do you have these?', 'find this', 'search this', 'please look for these'), you MUST set the category filter to null so it can be classified visually by the search engine.
    If they are choosing/purchasing a specific recommended item, or asking for more images of it, extract that description into selected_item_description. If they want more images, classify the intent as MORE_IMAGES.
    If they are asking about costs, extract the cost_params.

    Crucial: If the user message is a context-dependent confirmation (like "yes", "sure", "go ahead") to an assistant query/proposal in the history, resolve what they are confirming. For example, if the assistant proposed searching for recommended accessories and the user says "yes", extract those accessories' descriptions into the resolved_query_text parameter and set the intent as SEARCH.

    Few-Shot Classification Examples:
    
    Example 1:
    Context:
      Assistant: "Would you like me to run a search for these accessories (slide sandals, straw tote) now?"
    User Message: "yes"
    Output: {{
      "intent": "SEARCH",
      "filters": {{}},
      "resolved_query_text": "slide sandals, straw tote",
      "reasoning": "User confirmed searching for the proposed accessories."
    }}
    
    Example 2:
    Context:
      Assistant: "I suggest styling this dress with tortoiseshell sunglasses and a woven bag."
    User Message: "do you have these accessories in stock?"
    Output: {{
      "intent": "SEARCH",
      "filters": {{}},
      "resolved_query_text": "tortoiseshell sunglasses, woven bag",
      "reasoning": "User is checking the catalog availability of the recommended coordinates."
    }}
    
    Example 3:
    Context:
      (none)
    User Message: "do you have any necklaces in the store ?"
    Output: {{
      "intent": "SEARCH",
      "filters": {{"category": null}},
      "resolved_query_text": null,
      "reasoning": "User is querying the catalog for necklaces."
    }}
    
    Example 4:
    Context:
      Assistant: "Here are some options: 1. Lulus Dress (SKU: D-101), 2. Zara Dress (SKU: D-102)."
    User Message: "I want to checkout with the first one"
    Output: {{
      "intent": "CHAT",
      "filters": {{}},
      "selected_item_description": "Lulus Dress",
      "reasoning": "User wants to buy the first recommended dress from the previous turn."
    }}
    
    Example 5:
    Context:
      (none)
    User Message: "hello!"
    Output: {{
      "intent": "CHAT",
      "filters": {{}},
      "reasoning": "User sent a general greeting."
    }}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.1-pro-preview",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=IntentResult,
                temperature=0.1
            )
        )
        parsed = json.loads(response.text)
        
        # If we successfully resolved a context-dependent search text (like recommended accessories)
        resolved_text = parsed.get("resolved_query_text")
        if resolved_text and parsed.get("intent") == "SEARCH":
            print(f"Classifier resolved generic query to accessories: '{resolved_text}'. Bypassing active image context.")
            node_input["user_message"] = resolved_text
            node_input["image_base64"] = None
            user_message = resolved_text
            has_image = False
            
        # Override intent to SEARCH if user uploaded an image and query text is empty or a generic lookup instruction
        if has_image and parsed.get("intent") == "CHAT":
            msg_clean = user_message.strip().lower()
            if not msg_clean or msg_clean in ["", "find", "search", "this", "go", "please find", "find this", "search this"]:
                parsed["intent"] = "SEARCH"
            
        node_input["intent"] = parsed.get("intent", "CHAT")
        node_input["filters"] = parsed.get("filters", {})
        node_input["cost_params"] = parsed.get("cost_params")
        node_input["selected_item_description"] = parsed.get("selected_item_description")
        node_input["reasoning"] = parsed.get("reasoning", "")
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Classifier failed, defaulting to CHAT. Error:", e)
        node_input["intent"] = "CHAT"
        node_input["filters"] = {}
        node_input["cost_params"] = None
        
    print(f"[METRIC] intent_classifier_node completed in {time.time() - t0:.4f} seconds. Resolved intent: {node_input.get('intent')}")
    return node_input


# --- Semantic Caching Helpers ---

def check_semantic_cache(query_vector: list, similarity_threshold: float = 0.98, pipeline_option: str = "option_1") -> Optional[list]:
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
        table_name = "semantic_query_cache_v2" if pipeline_option == "option_2" else "semantic_query_cache"
        query = f"""
            SELECT results, (1 - (query_vector <=> %s::vector)) as similarity
            FROM {table_name}
            ORDER BY query_vector <=> %s::vector
            LIMIT 1;
        """
        cursor.execute(query, (query_vector, query_vector))
        row = cursor.fetchone()
        if row:
            results, similarity = row
            if similarity >= similarity_threshold:
                print(f"Semantic cache hit! Cosine similarity: {similarity:.4f}")
                cursor.close()
                conn.close()
                return results
        cursor.close()
        conn.close()
    except Exception as e:
        print("Semantic cache check failed:", e)
    return None

def write_semantic_cache(query_text: Optional[str], query_vector: list, results: list, pipeline_option: str = "option_1"):
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
        table_name = "semantic_query_cache_v2" if pipeline_option == "option_2" else "semantic_query_cache"
        cursor.execute(f"""
            INSERT INTO {table_name} (query_text, query_vector, results)
            VALUES (%s, %s, %s);
        """, (query_text, query_vector, json.dumps(results)))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print("Semantic cache write failed:", e)

def resolve_selected_object(user_message: str, identified_objects: List[Dict]) -> Optional[Dict]:
    if not user_message or not identified_objects:
        return None
    try:
        # Ask Gemini to match the user's text selection to one of the identified objects
        labels = [f"{i}: {obj['label']}" for i, obj in enumerate(identified_objects)]
        prompt = f"""
        User message: "{user_message}"
        They are attempting to select one of these identified items: {labels}.
        Return ONLY a JSON object with key "index" containing the 0-based integer index of the selected item.
        If the user did not make a clear selection or is asking an unrelated question, return -1.
        """
        client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
        response = client.models.generate_content(
            model="gemini-3.1-pro-preview",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1
            )
        )
        data = json.loads(response.text)
        idx = int(data.get("index", -1))
        if 0 <= idx < len(identified_objects):
            return identified_objects[idx]
    except Exception as e:
        print("Failed to resolve selected object:", e)
    return None

def resolve_sku_from_history(user_message: str, chat_history: List[Dict]) -> Optional[str]:
    if not chat_history:
        return None
    try:
        last_assistant_msg = None
        for msg in reversed(chat_history):
            if msg.get("role") == "assistant" and (msg.get("search_results") or "SKU:" in msg.get("text", "")):
                last_assistant_msg = msg
                break
        
        if not last_assistant_msg:
            return None
            
        prompt = f"""
        User is asking for more images/details or selecting a product: "{user_message}"
        Here are the products recommended in the last stylist response:
        """
        
        if last_assistant_msg.get("search_results"):
            for r in last_assistant_msg["search_results"]:
                prompt += f"- SKU: {r['sku']}, Brand: {r['catalog_metadata'].get('brand')}, Category: {r['catalog_metadata'].get('category')}, Price: {r['catalog_metadata'].get('price')}\n"
        else:
            prompt += last_assistant_msg.get("text", "")
            
        prompt += """
        Analyze the user query and return ONLY a JSON object with key "sku" containing the string SKU ID of the product they are referring to.
        If you cannot identify the product, return null.
        """
        
        client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
        response = client.models.generate_content(
            model="gemini-3.1-pro-preview",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1
            )
        )
        data = json.loads(response.text)
        return data.get("sku")
    except Exception as e:
        print("Failed to resolve SKU from history:", e)
    return None

def fetch_all_product_images(sku: str, pipeline_option: str = "option_1") -> list:
    sku_base = sku.split("_")[0] if "_" in sku else sku
    table = "product_catalog_v2" if pipeline_option in ["option_2", "option_4"] else "product_catalog"
    try:
        conn = psycopg2.connect(DB_CONN)
        cursor = conn.cursor()
        query = f"""
            SELECT sku, gcs_uri, brand, price, category, gender, color, pattern, material
            FROM {table}
            WHERE sku LIKE %s OR sku = %s
            ORDER BY sku;
        """
        cursor.execute(query, (f"{sku_base}_%", sku_base))
        rows = cursor.fetchall()
        results = []
        for row in rows:
            results.append({
                "sku": row[0],
                "similarity_score": 1.0,
                "image_url": get_gcs_url(row[1]),
                "catalog_metadata": {
                    "brand": row[2],
                    "price": float(row[3]),
                    "category": row[4],
                    "gender": row[5],
                    "color": row[6],
                    "pattern": row[7],
                    "material": row[8]
                }
            })
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        print("Database query failed for product images:", e)
        return []

class NormalizedBoundingBox(BaseModel):
    x_min: float = Field(..., description="Min X coordinate between 0.0 and 1.0")
    y_min: float = Field(..., description="Min Y coordinate between 0.0 and 1.0")
    x_max: float = Field(..., description="Max X coordinate between 0.0 and 1.0")
    y_max: float = Field(..., description="Max Y coordinate between 0.0 and 1.0")

class DetectedObject(BaseModel):
    object_label: str = Field(..., description="Name of the clothing/apparel item")
    confidence: float = Field(..., description="Confidence score between 0.0 and 1.0")
    bounding_box: NormalizedBoundingBox = Field(..., description="Bounding box coordinates")

class GeminiSegmentationResult(BaseModel):
    detections: List[DetectedObject] = Field(..., description="List of detected objects")

@node
async def visual_search_node(node_input: Any) -> dict:
    """
    Executes Vision segmentation and vector search in AlloyDB.
    Includes semantic caching, category self-correction, and low-confidence visual search fallback.
    """
    global client
    if client is None:
        client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
        
    t0 = time.time()
    intent = node_input.get("intent")
    if intent not in ["SEARCH", "MORE_IMAGES"]:
        return node_input

    chat_history = node_input.get("chat_history", [])
    user_message = node_input.get("user_message", "")

    pipeline_option = node_input.get("pipeline_option", "option_1")
    
    if intent == "MORE_IMAGES":
        sku = resolve_sku_from_history(user_message, chat_history)
        if sku:
            print(f"MORE_IMAGES: Resolved SKU '{sku}' from history (Option: {pipeline_option}).")
            results = fetch_all_product_images(sku, pipeline_option=pipeline_option)
            node_input["search_results"] = results
        else:
            print("MORE_IMAGES: Could not resolve SKU from history.")
            node_input["search_results"] = []
        return node_input

    image_base64 = node_input.get("image_base64")
    user_message = node_input.get("user_message", "")
    filters = node_input.get("filters", {})
    top_k = node_input.get("top_k", 10)
    pipeline_option = node_input.get("pipeline_option", "option_1")
    
    # Trust category extracted from text prompt first, as text is a high-precision filter
    detected_category = filters.get("category")
    bounding_box = None
    
    # If text-only search, check Redis exact query cache first to return in < 1ms
    if user_message and not image_base64 and redis_client:
        cache_key_prefix = "cache_v2" if pipeline_option in ["option_2", "option_4"] else "cache"
        cache_key = f"{cache_key_prefix}:query:{user_message.strip().lower()}:{detected_category or 'all'}"
        try:
            cached = redis_client.get(cache_key)
            if cached:
                print(f"Redis exact query cache hit for '{user_message}' (Option: {pipeline_option})")
                node_input["search_results"] = json.loads(cached)
                return node_input
        except Exception as e:
            print("Redis exact query cache check failed:", e)

    try:
        # 1. If image uploaded, crop & localize apparel objects
        if image_base64:
            image_bytes = base64.b64decode(image_base64)
            
            # Save temporary crop image to simulate visual search database match
            cropped_filename = "cropped_temp.jpg"
            cropped_path = os.path.join(STATIC_DIR, cropped_filename)
            try:
                with open(cropped_path, "wb") as f:
                    f.write(image_bytes)
            except Exception as e:
                print("Failed to save crop locally:", e)
                
            label_map = {
                "Pants": "Bottomwear", "Jeans": "Bottomwear", "Trousers": "Bottomwear", "Shorts": "Bottomwear",
                "Shirt": "Topwear", "T-shirt": "Topwear", "Top": "Topwear", "Sweater": "Topwear", "Jacket": "Topwear",
                "Kurta": "Topwear", "Kurtis": "Topwear", "Sherwani": "Topwear",
                "Dress": "Dress", "Skirt": "Bottomwear", "Saree": "Dress", "Lehenga": "Dress", "Anarkali": "Dress",
                "Footwear": "Footwear", "Shoes": "Footwear", "Sandals": "Footwear", "Flats": "Footwear", "Heels": "Footwear",
                "Handbag": "Accessories", "Bag": "Accessories", "Backpack": "Accessories", "Luggage & bags": "Accessories", "Briefcase": "Accessories"
            }
            identified_objects = []

            # Option 2: Use Gemini 3.5 Flash for Object Segmentation
            if pipeline_option == "option_2":
                try:
                    prompt = """
                    You are a highly precise fashion object localization and classification assistant for E-Commerce Fashion Marketplace, India's largest fashion e-commerce platform.
                    
                    Your task is to locate all main clothing, apparel, ethnic wear, and accessory items in this image.
                    Identify each item using its specific product type name. Use standard Fashion taxonomy and Indian fashion terminology where applicable:
                    - Specific terms: Kurta, Saree, Lehenga, Sherwani, Shirt, T-shirt, Jeans, Trousers, Shorts, Dress, Skirt, Jacket, Sweater, Sneakers, Heels, Flats, Sandals, Handbag, Backpack.
                    - Avoid generic terms like 'Top' or 'Bottomwear' if a more specific name (like 'Shirt', 'T-shirt', 'Kurta', 'Jeans', or 'Trousers') applies.
                    
                    Provide the location bounding box (normalized coordinates between 0.0 and 1.0) and a confidence score.
                    """
                    response = client.models.generate_content(
                        model="gemini-3.1-pro-preview",
                        contents=[
                            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                            prompt
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=GeminiSegmentationResult,
                            temperature=0.1
                        )
                    )
                    data = json.loads(response.text)
                    detections = data.get("detections", [])
                    
                    for obj in detections:
                        lbl = obj.get("object_label")
                        # Normalize common labels
                        lbl_clean = "Top" if lbl == "Topwear" else ("Pants" if lbl == "Bottomwear" else lbl)
                        if lbl_clean in label_map or lbl in label_map:
                            lbl_matched = lbl_clean if lbl_clean in label_map else lbl
                            box = obj.get("bounding_box", {})
                            x_min = float(box.get("x_min", 0.0))
                            y_min = float(box.get("y_min", 0.0))
                            x_max = float(box.get("x_max", 1.0))
                            y_max = float(box.get("y_max", 1.0))
                            
                            # Normalization check for 0-1000 coordinates range fallback
                            x_min = x_min / 1000.0 if x_min > 1.0 else x_min
                            y_min = y_min / 1000.0 if y_min > 1.0 else y_min
                            x_max = x_max / 1000.0 if x_max > 1.0 else x_max
                            y_max = y_max / 1000.0 if y_max > 1.0 else y_max
                            
                            identified_objects.append({
                                "label": lbl_matched,
                                "confidence": float(obj.get("confidence", 0.9)),
                                "bounding_box": {
                                    "x_min": x_min,
                                    "y_min": y_min,
                                    "x_max": x_max,
                                    "y_max": y_max
                                }
                            })
                except Exception as ex:
                    print("Gemini segmentation failed inside agent node:", ex)
                    identified_objects = []

            # Option 1: Use standard Cloud Vision API
            else:
                if vision_client:
                    vision_image = vision.Image(content=image_bytes)
                    response = vision_client.object_localization(image=vision_image)
                    objects = response.localized_object_annotations
                    
                    for obj in objects:
                        if obj.name in label_map:
                            vertices = obj.bounding_poly.normalized_vertices
                            if len(vertices) >= 4:
                                identified_objects.append({
                                    "label": obj.name,
                                    "confidence": float(obj.score),
                                    "bounding_box": {
                                        "x_min": float(vertices[0].x),
                                        "y_min": float(vertices[0].y),
                                        "x_max": float(vertices[2].x),
                                        "y_max": float(vertices[2].y)
                                    }
                                })
                
                # Check user selection if multiple items exist
                selected_obj = None
                if len(identified_objects) > 1 and user_message:
                    selected_obj = resolve_selected_object(user_message, identified_objects)
                
                # If there are multiple items, and user hasn't selected one yet,
                # we STOP search, report identified_objects to let the chat flow ask follow-up questions
                if len(identified_objects) > 1 and not selected_obj:
                    node_input["identified_objects"] = identified_objects
                    node_input["search_results"] = []
                    node_input["intent"] = "CHAT"
                    return node_input
                
                # Use selected item, or default to first item if single item detected
                target_obj = selected_obj if selected_obj else (identified_objects[0] if identified_objects else None)
                if target_obj:
                    bounding_box = target_obj["bounding_box"]
                    mapped_cat = label_map.get(target_obj["label"])
                    if mapped_cat:
                        detected_category = mapped_cat

            # Crop target object before generating visual search embedding
            if bounding_box:
                try:
                    from PIL import Image
                    import io
                    img = Image.open(io.BytesIO(image_bytes))
                    width, height = img.size
                    x_min = int(bounding_box["x_min"] * width)
                    y_min = int(bounding_box["y_min"] * height)
                    x_max = int(bounding_box["x_max"] * width)
                    y_max = int(bounding_box["y_max"] * height)
                    
                    cropped_img = img.crop((x_min, y_min, x_max, y_max))
                    buffered = io.BytesIO()
                    cropped_img.save(buffered, format="JPEG")
                    image_base64 = base64.b64encode(buffered.getvalue()).decode()
                    print(f"Backend cropped selected target object '{target_obj['label']}' for search.")
                except Exception as crop_ex:
                    print("Backend object cropping failed:", crop_ex)
            
            # Use Gemini to predict category from the image if not extracted from text
            if not detected_category:
                try:
                    classification_response = client.models.generate_content(
                        model="gemini-3.1-pro-preview",
                        contents=[
                            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                            "Analyze this apparel image. Return ONLY a structured JSON with key: category (one of: Topwear, Bottomwear, Dress, Footwear, Accessories)."
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            temperature=0.1
                        )
                    )
                    class_data = json.loads(classification_response.text)
                    cat = class_data.get("category")
                    # Handle if returned as list of dicts robustly
                    if isinstance(class_data, list) and len(class_data) > 0:
                        cat = class_data[0].get("category")
                        
                    if cat in ["Topwear", "Bottomwear", "Dress", "Footwear", "Accessories"]:
                        detected_category = cat
                except Exception as ex:
                    print("Gemini image category extraction failed:", ex)
                    detected_category = None
                    
        # 2. Get Multimodal Embedding
        if pipeline_option in ["option_2", "option_4", "option_5"]:
            try:
                contents_to_embed = []
                if image_base64:
                    contents_to_embed.append(types.Part.from_bytes(data=base64.b64decode(image_base64), mime_type="image/jpeg"))
                if user_message:
                    contents_to_embed.append(types.Part.from_text(text=user_message))
                if not contents_to_embed:
                    contents_to_embed.append(types.Part.from_text(text="clothing"))
                
                response = client.models.embed_content(
                    model="gemini-embedding-2",
                    contents=contents_to_embed
                )
                embeddings = response.embeddings
                if len(embeddings) > 1:
                    query_vector = [(i + t) / 2.0 for i, t in zip(embeddings[0].values, embeddings[1].values)]
                else:
                    query_vector = embeddings[0].values
                success = True
            except Exception as e:
                print(f"Embedding generation failed for pipeline {pipeline_option} in agent:", e)
                query_vector = []
                success = False
        else:
            token = get_access_token()
            url = f"https://{LOCATION}-aiplatform.googleapis.com/v1/projects/{PROJECT_ID}/locations/{LOCATION}/publishers/google/models/multimodalembedding:predict"
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
            
            instance = {}
            if image_base64:
                instance["image"] = {"bytesBase64Encoded": image_base64}
            if user_message:
                instance["text"] = user_message
                
            if not instance:
                instance["text"] = "clothing"
                
            payload = {"instances": [instance]}
            resp = requests.post(url, headers=headers, json=payload)
            
            success = resp.status_code == 200
            if success:
                prediction = resp.json()["predictions"][0]
                img_emb = prediction.get("imageEmbedding", [])
                txt_emb = prediction.get("textEmbedding", [])
                
                if img_emb and txt_emb:
                    query_vector = [(i + t) / 2.0 for i, t in zip(img_emb, txt_emb)]
                elif txt_emb:
                    query_vector = txt_emb
                else:
                    query_vector = img_emb

        if success and query_vector:
            # Check if this query embedding exists in our semantic query cache
            # (Slice to 768 dimensions for option_5 cache lookup, 3072 for others)
            cache_vector = query_vector[:768] if pipeline_option == "option_5" else query_vector
            cached_results = check_semantic_cache(cache_vector, pipeline_option=pipeline_option)
            if cached_results is not None:
                db_results = cached_results
            else:
                db_results = []
                
                # --- Pipeline Option 5: Decoupled Custom Search (Vertex AI ScaNN + Cloud Spanner) ---
                if pipeline_option == "option_5":
                    try:
                        from google.cloud.aiplatform import IndexEndpoint
                        index_endpoint_id = os.getenv("VERTEX_INDEX_ENDPOINT_ID", VERTEX_INDEX_ENDPOINT_ID)
                        index_endpoint = IndexEndpoint(index_endpoint_name=index_endpoint_id)
                        
                        # Query ScaNN with the 768-dim sliced vector
                        scann_query = query_vector[:768]
                        resp_scann = index_endpoint.find_neighbors(
                            deployed_index_id="ecommerce_scann_deployed_index",
                            queries=[scann_query],
                            num_neighbors=top_k * 3
                        )
                        
                        product_ids = []
                        scores_map = {}
                        for neighbor in resp_scann[0]:
                            pid = neighbor.id
                            product_ids.append(pid)
                            scores_map[pid] = neighbor.distance
                            
                        if product_ids and SPANNER_AVAILABLE and spanner_db:
                            with spanner_db.snapshot() as snapshot:
                                query_str = """
                                    SELECT sku, gcs_uri, brand, price, category, gender, color, pattern, material
                                    FROM product_catalog_v2
                                    WHERE sku IN UNNEST(@ids)
                                """
                                spanner_results = snapshot.execute_sql(
                                    query_str,
                                    params={"ids": product_ids},
                                    param_types={"ids": spanner.param_types.Array(spanner.param_types.String)}
                                )
                                
                                for row in spanner_results:
                                    sku = row[0]
                                    db_results.append({
                                        "sku": sku,
                                        "similarity_score": scores_map.get(sku, 0.85),
                                        "image_url": get_gcs_url(row[1]),
                                        "catalog_metadata": {
                                            "brand": row[2],
                                            "price": float(row[3]),
                                            "category": row[4],
                                            "gender": row[5],
                                            "color": row[6],
                                            "pattern": row[7],
                                            "material": row[8]
                                        }
                                    })
                            db_results.sort(key=lambda x: x["similarity_score"], reverse=True)
                            print(f"[Agent] Option 5 Live ScaNN + Spanner returned {len(db_results)} matches.")
                    except Exception as span_err:
                        print("Option 5 search inside agent workflow failed, falling back to local PGVector:", span_err)
                        db_results = []
                        
                    # Fallback to local AlloyDB vector search for Option 5 if live services fail
                    if not db_results:
                        try:
                            db_results = search_vector_in_db(query_vector, category=detected_category, top_k=top_k, pipeline_option="option_2")
                        except Exception as fb_err:
                            print("Option 5 local fallback search failed:", fb_err)
                            
                else:
                    # Perform search in AlloyDB with the category constraint for Option 1, 2, 4
                    db_results = search_vector_in_db(query_vector, category=detected_category, top_k=top_k, pipeline_option=pipeline_option)
                
                # --- Category filtering & Fallbacks ---
                # Apply post-filtering by category for live Option 5 results
                if pipeline_option == "option_5" and detected_category and db_results:
                    filtered_results = [r for r in db_results if r["catalog_metadata"]["category"].lower() == detected_category.lower()]
                    
                    # If post-filtering by category emptied our list, run a fallback category search on AlloyDB
                    if not filtered_results:
                        print(f"ScaNN neighbors had no items matching category '{detected_category}'. Running AlloyDB fallback category search...")
                        try:
                            filtered_results = search_vector_in_db(query_vector, category=detected_category, top_k=top_k, pipeline_option="option_2")
                        except Exception as fb_err:
                            print("Fallback category search failed:", fb_err)
                    db_results = filtered_results

                # --- Fallback Query Logic (for Option 1, 2, 4) ---
                if pipeline_option != "option_5":
                    best_score = db_results[0]["similarity_score"] if db_results else 0.0
                    user_requested_category = filters.get("category") is not None
                    if not user_requested_category and detected_category:
                        if best_score < 0.70:
                            global_results = search_vector_in_db(query_vector, category=None, top_k=top_k, pipeline_option=pipeline_option)
                            global_best_score = global_results[0]["similarity_score"] if global_results else 0.0
                            if global_best_score > best_score:
                                print(f"Global search found a better visual match ({global_best_score:.3f} vs {best_score:.3f}). Overriding category filter.")
                                db_results = global_results
                
                # Exclude matches with poor or negative similarity
                threshold = 0.25 if image_base64 else 0.15
                if db_results:
                    db_results = [r for r in db_results if r["similarity_score"] >= threshold]
                
                # Save query results to semantic query cache
                write_semantic_cache(user_message, cache_vector, db_results, pipeline_option=pipeline_option)
            
            # Post-filter by price if limit is set
            max_price = filters.get("max_price")
            if max_price and db_results:
                db_results = [r for r in db_results if r["catalog_metadata"]["price"] <= max_price]
                
            # Post-filter by color if set
            color_filt = filters.get("color")
            if color_filt and db_results:
                color_filt = color_filt.lower()
                db_results = [r for r in db_results if color_filt in r["catalog_metadata"]["color"].lower()]
                
            node_input["search_results"] = db_results
            
            # Save to Redis exact query cache for text-only searches (TTL: 24 hours)
            if user_message and not image_base64 and redis_client:
                cache_key = f"cache:query:{user_message.strip().lower()}:{detected_category or 'all'}"
                try:
                    redis_client.setex(cache_key, 86400, json.dumps(db_results))
                    print(f"Saved results to Redis query cache for '{user_message}'")
                except Exception as ex:
                    print("Failed to save to Redis query cache:", ex)
        else:
            if pipeline_option == "option_2":
                print("Option 2 query embedding generation failed in agent.")
            else:
                err_msg = resp.text if 'resp' in locals() else "No response object"
                print("Vertex embedding REST call failed:", err_msg)
            node_input["search_results"] = []
            
    except Exception as e:
        print("Visual Search node execution failed:", e)
        node_input["search_results"] = []
        
    print(f"[METRIC] visual_search_node completed in {time.time() - t0:.4f} seconds. Results found: {len(node_input.get('search_results', []))}")
    return node_input


@node
async def admin_node(node_input: Any) -> dict:
    """
    Executes admin queries: trigger catalog ingestion or query statistics.
    """
    intent = node_input.get("intent")
    if intent not in ["ADMIN_INGEST", "ADMIN_STATS"]:
        return node_input

    if intent == "ADMIN_INGEST":
        import subprocess
        import sys
        try:
            # Trigger ingestion job script as a subprocess
            result = subprocess.run(
                [sys.executable, "catalog_ingestion_job.py"],
                capture_output=True,
                text=True
            )
            node_input["admin_output"] = {
                "status": "success" if result.returncode == 0 else "error",
                "logs": result.stdout,
                "errors": result.stderr
            }
        except Exception as e:
            node_input["admin_output"] = {"status": "error", "logs": str(e)}
            
    elif intent == "ADMIN_STATS":
        from google.cloud import storage
        gcs_count = 0
        db_count = 0
        
        try:
            # 1. GCS count
            storage_client = storage.Client()
            bucket = storage_client.bucket("ecommerce-image-search-catalog-darktorch")
            blobs = bucket.list_blobs(prefix="raw_images/")
            for blob in blobs:
                if blob.name.lower().endswith(('.jpg', '.jpeg', '.png')) and "__MACOSX" not in blob.name:
                    gcs_count += 1
            
            # 2. AlloyDB count
            conn = psycopg2.connect(DB_CONN)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM product_catalog;")
            db_count = cursor.fetchone()[0]
            cursor.close()
            conn.close()
            
            node_input["admin_output"] = {
                "status": "success",
                "gcs_raw_images": gcs_count,
                "db_indexed_items": db_count
            }
        except Exception as e:
            node_input["admin_output"] = {"status": "error", "message": str(e)}
            
    return node_input


@node
async def cost_node(node_input: Any) -> dict:
    """
    Calculates pipeline infrastructure costs.
    """
    if node_input.get("intent") != "COST":
        return node_input

    params = node_input.get("cost_params")
    if not params:
        params = CostParams() # fallbacks
    else:
        # Reconstruct Pydantic if it is a dict
        if isinstance(params, dict):
            params = CostParams(**params)
            
    # Pricing configs matching UI formulas
    REGIONAL_BASE = {
        "asia-south1 (Mumbai)": {"alloydb": 185.0, "gcs": 0.023, "run": 0.000018},
        "us-central1 (Iowa)": {"alloydb": 165.0, "gcs": 0.020, "run": 0.000015},
        "europe-west3 (Frankfurt)": {"alloydb": 195.0, "gcs": 0.023, "run": 0.000019},
        "asia-east1 (Taiwan)": {"alloydb": 175.0, "gcs": 0.022, "run": 0.000017}
    }
    
    region_key = params.region
    # Handle matching if region is key or contains region name
    matched_region = "asia-south1 (Mumbai)"
    for k in REGIONAL_BASE.keys():
        if k in region_key or region_key in k:
            matched_region = k
            break
            
    pricing = REGIONAL_BASE[matched_region]
    discount = params.discount_pct / 100.0
    
    searches_monthly = params.daily_searches * 30.4
    ingest_daily = params.monthly_ingestions / 30.4
    
    # 1. Vision API (Object Localization)
    vision_monthly = (searches_monthly * (1.50 / 1000)) * (1 - discount)
    
    # 2. Multimodal Embeddings (Text + Visual searches)
    embed_monthly = ((searches_monthly + params.monthly_ingestions) * (0.001 / 1000)) * (1 - discount)
    
    # 3. Gemini 3.5 Flash Model (Ingestion Enrichment + Stylist Chat queries)
    gemini_ingest = params.monthly_ingestions * 0.0000725
    gemini_chat = searches_monthly * 0.000165
    gemini_monthly = (gemini_ingest + gemini_chat) * (1 - discount)
    
    # 4. Cloud Run Serverless (Dual Hosts: Streamlit Frontend + API Backend)
    run_monthly = (((searches_monthly * pricing["run"] * 2.0) + (1.00 * 30.4))) * (1 - discount)
    
    # 5. GCS Storage (Assume 10GB default storage)
    gcs_monthly = (10.0 * pricing["gcs"]) * (1 - discount)
    
    # 6. AlloyDB Database
    alloydb_monthly = pricing["alloydb"] * (1 - discount)
    
    # 7. Memorystore for Redis (1GB Basic Cache Instance)
    redis_monthly = 11.00 * (1 - discount)
    
    # 8. Serverless Networking (Direct VPC Egress Connector)
    vpc_egress_monthly = 0.00  # Direct VPC egress is free, bypassing VPC connector fees
    
    total_monthly = (
        vision_monthly + embed_monthly + gemini_monthly + 
        run_monthly + gcs_monthly + alloydb_monthly + 
        redis_monthly + vpc_egress_monthly
    )
    
    node_input["cost_breakdown"] = {
        "region": matched_region,
        "variables": {
            "daily_searches": params.daily_searches,
            "monthly_ingestions": params.monthly_ingestions,
            "discount_applied": f"{params.discount_pct}%"
        },
        "itemized_monthly_usd": {
            "Vertex AI Vision (Segmentation)": round(vision_monthly, 3),
            "Vertex AI Embeddings": round(embed_monthly, 3),
            "Gemini 3.5 Flash (AI Stylist & Ingestion)": round(gemini_monthly, 3),
            "Cloud Run Serverless Compute (Dual Hosts)": round(run_monthly, 3),
            "Google Cloud Storage": round(gcs_monthly, 3),
            "AlloyDB Vector Database": round(alloydb_monthly, 3),
            "Memorystore for Redis Cache": round(redis_monthly, 3),
            "Direct VPC Egress Network Connection": round(vpc_egress_monthly, 3)
        },
        "total_monthly_usd": round(total_monthly, 2),
        "total_daily_usd": round(total_monthly / 30.4, 2)
    }
    
    return node_input


@node
async def chat_response_node(node_input: Any) -> dict:
    """
    Synthesizes the final stylist-themed response based on the intent outputs.
    """
    global client
    if client is None:
        client = genai.Client(vertexai=True, project=PROJECT_ID, location="global")
        
    t0 = time.time()
    intent = node_input.get("intent", "CHAT")
    filters = node_input.get("filters", {})
    user_message = node_input.get("user_message", "")
    history = node_input.get("chat_history", [])
    
    # Construct context from execution nodes
    context = f"Detected Intent: {intent}\n"
    if filters:
        context += f"Parsed Filters: {json.dumps(filters)}\n"
        
    selected_item = node_input.get("selected_item_description")
    if selected_item:
        context += f"User Choice: Selected item '{selected_item}' from the styling guides/recommendations in past messages to BUY/PURCHASE.\n"
        
    identified_objects = node_input.get("identified_objects", [])
    if identified_objects:
        context += f"Identified Objects in Photo: {[obj['label'] for obj in identified_objects]}\n"
        
    if intent in ["SEARCH", "MORE_IMAGES"]:
        results = node_input.get("search_results", [])
        context += f"Search Results Found: {len(results)} items.\n"
        if results:
            context += "Items details:\n"
            for item in results:
                context += f"- SKU: {item['sku']}, Similarity: {item['similarity_score']:.3f}, Brand: {item['catalog_metadata']['brand']}, Price: ₹{item['catalog_metadata']['price']}, Category: {item['catalog_metadata']['category']}, Color: {item['catalog_metadata']['color']}\n"
        else:
            context += "No matching items found in the database catalog.\n"
            
    elif intent in ["ADMIN_INGEST", "ADMIN_STATS"]:
        out = node_input.get("admin_output", {})
        context += f"Admin Operation Result: {json.dumps(out)}\n"
        
    elif intent == "COST":
        cb = node_input.get("cost_breakdown", {})
        context += f"Cost Breakdown Result: {json.dumps(cb)}\n"

    # Call Gemini 3.5 Flash to synthesize the conversational chat reply
    system_instruction = (
        "You are an elegant AI Personal Stylist and Shopping Assistant for the ZiWan search platform. "
        "Your responses should be friendly, styling-focused, and premium. "
        "If 'User Choice' is listed in the context, look at the chat history, identify the exact product from the previous recommendations "
        "(e.g. if they say 'second dress', identify the second dress mentioned in the previous stylist recommendation list), "
        "present ONLY that specific product's details (Brand, Category, Price, SKU) in a formatted table under the header "
        "'### Your Selected Item', and generate a polite stylist confirmation asking if they want to proceed to checkout. "
        "Crucial: If the user refers to an item to purchase/select, but no products with SKUs were actually recommended in the previous messages, do NOT generate a product table. Instead, explain that you need to search for the item first to confirm availability and ask them if they want to run a search. "
        "Do NOT mention any other products or suggest unrelated coordinate items. "
        "If intent is MORE_IMAGES, politely present all the alternative images/angles of the requested product (returned in the search results context), explaining that these represent the different views and angles available in our catalog for that item. "
        "If search results are provided in the context (under SEARCH intent), present them clearly with brand, price, SKU. "
        "Suggest coordinate outfits or explain matches based on color or category. "
        "If cost modeling or admin statistics are in the context, output the metrics/prices in a clear format (e.g. Markdown tables). "
        "If no search matches exist but 'Identified Objects in Photo' are listed in the context, present these options to the user "
        "and ask them which item they are interested in most. Make it interactive (e.g. 'I noticed multiple items: Item 1, Item 2. Which one would you like to explore?'). "
        "If no search matches exist and no objects are listed, politely offer guidance on how they can refine their visual crop or search description. "
        "Crucial Product Constraints: Our store database catalog ONLY carries products in these categories: Topwear, Bottomwear, Dress, Footwear, and Accessories (handbags/bags/backpacks). If the user asks about any other category that we do not support (such as necklaces, jewelry, rings, watches, hats, etc.), you MUST explicitly state that we do not carry/have this category of items in our store catalog, rather than suggesting you can run a tailored search for it."
    )
    
    # Format messages history
    contents = []
    # Add history
    for msg in history:
        role = "user" if msg.get("role") == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.get("text", ""))]))
        
    # Append current context and query
    user_content = f"Context details:\n{context}\n\nUser Question: {user_message}"
    
    # Append crop image if uploaded
    parts = []
    if node_input.get("image_base64"):
        parts.append(types.Part.from_bytes(data=base64.b64decode(node_input["image_base64"]), mime_type="image/jpeg"))
    parts.append(types.Part.from_text(text=user_content))
    contents.append(types.Content(role="user", parts=parts))

    try:
        response = client.models.generate_content(
            model="gemini-3.1-pro-preview",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3
            )
        )
        node_input["agent_reply"] = response.text
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Gemini response synthesis failed:", e)
        node_input["agent_reply"] = "I apologize, but I encountered an error processing your query. How else can I assist you with styling today?"
        
    print(f"[METRIC] chat_response_node completed in {time.time() - t0:.4f} seconds.")
    return node_input
