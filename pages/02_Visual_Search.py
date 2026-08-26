import streamlit as st
import requests
import base64
import io
from PIL import Image, ImageDraw
import time

# Set page config
st.set_page_config(
    page_title="ZiWan Fashion Search Next-Gen AI Visual Search",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Apply Rich Aesthetics via Custom CSS injection
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Playfair+Display:ital,wght@0,600;1,400&display=swap');

/* Global Style Overrides */
html, body, [class*="css"] {
    font-family: 'Outfit', sans-serif;
    background-color: #0f0f12;
    color: #f3f4f6;
}

/* Header & Title Styling */
.main-header {
    background: linear-gradient(135deg, #ff3f6c 0%, #ff80a0 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-family: 'Outfit', sans-serif;
    font-weight: 800;
    font-size: 3rem;
    margin-bottom: 0.5rem;
    text-align: center;
}

.subheader {
    font-size: 1.2rem;
    color: #9ca3af;
    text-align: center;
    margin-bottom: 2.5rem;
    font-weight: 300;
}

/* Glassmorphism Containers */
.glass-panel {
    background: rgba(255, 255, 255, 0.03);
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(16px);
    padding: 24px;
    margin-bottom: 24px;
}

/* Custom button overrides */
div.stButton > button:first-child {
    background: linear-gradient(135deg, #ff3f6c 0%, #ff6080 100%);
    color: white;
    border: none;
    padding: 0.6rem 2rem;
    font-weight: 600;
    font-size: 1.1rem;
    border-radius: 50px;
    transition: all 0.3s ease;
    box-shadow: 0 4px 15px rgba(255, 63, 108, 0.4);
    width: 100%;
}

div.stButton > button:first-child:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(255, 63, 108, 0.6);
    background: linear-gradient(135deg, #ff6080 0%, #ff3f6c 100%);
}

/* Card layout for product results */
.product-card {
    background: rgba(255, 255, 255, 0.04);
    border-radius: 12px;
    border: 1px solid rgba(255, 255, 255, 0.05);
    padding: 16px;
    text-align: center;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.product-card:hover {
    transform: translateY(-5px);
    border-color: rgba(255, 63, 108, 0.4);
    box-shadow: 0 8px 30px rgba(0,0,0,0.3);
}

.product-brand {
    font-size: 0.9rem;
    color: #9ca3af;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 10px;
}

.product-title {
    font-size: 1.1rem;
    font-weight: 600;
    margin: 4px 0;
    color: #f3f4f6;
}

.product-price {
    font-size: 1.2rem;
    font-weight: 700;
    color: #ff3f6c;
}

.product-score {
    display: inline-block;
    background: rgba(255, 63, 108, 0.15);
    color: #ff3f6c;
    font-size: 0.8rem;
    padding: 3px 8px;
    border-radius: 20px;
    margin-top: 8px;
    font-weight: 600;
}

/* Custom input styling */
div.stTextInput > div > div > input {
    background-color: #1f2026 !important;
    color: #f3f4f6 !important;
    border: 1px solid rgba(255, 255, 255, 0.1) !important;
    border-radius: 8px;
}

div.stTextInput > div > div > input:focus {
    border-color: #ff3f6c !important;
    box-shadow: 0 0 0 1px #ff3f6c !important;
}
</style>
""", unsafe_allow_html=True)

# Main Title Header
st.markdown("<div class='main-header'>ZiWan Fashion Search</div>", unsafe_allow_html=True)
st.markdown("<div class='subheader'>Search catalog natively using AI Segmentation & Multimodal Embeddings</div>", unsafe_allow_html=True)

# Backend URL config
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8002")

# Check if Backend API is running
backend_running = False
try:
    # A simple request or ping to test connectivity. We can try to hit documentation endpoint as ping.
    # We increase timeout to 12s to accommodate Google Cloud Run serverless cold starts.
    response = requests.get(f"{BACKEND_URL}/docs", timeout=12)
    if response.status_code == 200:
        backend_running = True
except Exception:
    pass

if not backend_running:
    st.error("⚠️ The FastAPI backend is not running. Please start the backend on port 8002 to enable search functionality.")
    st.stop()

# Keep track of states
# Keep track of states for both options
if "chat_session_id_option_1" not in st.session_state:
    import uuid
    st.session_state.chat_session_id_option_1 = f"st_sess_opt1_{uuid.uuid4().hex[:6]}"
if "chat_session_id_option_2" not in st.session_state:
    import uuid
    st.session_state.chat_session_id_option_2 = f"st_sess_opt2_{uuid.uuid4().hex[:6]}"
if "chat_session_id_option_3" not in st.session_state:
    import uuid
    st.session_state.chat_session_id_option_3 = f"st_sess_opt3_{uuid.uuid4().hex[:6]}"
if "chat_session_id_option_4" not in st.session_state:
    import uuid
    st.session_state.chat_session_id_option_4 = f"st_sess_opt4_{uuid.uuid4().hex[:6]}"
if "chat_session_id_option_5" not in st.session_state:
    import uuid
    st.session_state.chat_session_id_option_5 = f"st_sess_opt5_{uuid.uuid4().hex[:6]}"

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

if "segmentations" not in st.session_state:
    st.session_state.segmentations = None
if "image_base64" not in st.session_state:
    st.session_state.image_base64 = None
if "uploaded_file_name" not in st.session_state:
    st.session_state.uploaded_file_name = None
if "classic_search_results" not in st.session_state:
    st.session_state.classic_search_results = None

if "last_ingestion_log" not in st.session_state:
    st.session_state.last_ingestion_log = None
if "last_upload_status" not in st.session_state:
    st.session_state.last_upload_status = None

# Navigation
tab_selected = st.sidebar.radio("Navigate Page", ["🛍️ Customer Visual Search", "⚙️ Admin Catalog Portal", "💰 Cost Calculator"])

# Sidebar settings
with st.sidebar:
    st.markdown("### 🛍️ Search & Agent Settings")
    top_k = st.slider("Max Results to Return", min_value=1, max_value=10, value=3)
    
    st.markdown("---")
    st.markdown("### 🛠️ UI Mode")
    app_mode = st.selectbox(
        "Application Mode",
        ["Interactive Chat Stylist", "Direct Crop & Search (No Chat)"],
        key="app_view_mode",
        index=0
    )
    
    st.markdown("---")
    st.markdown("### 🔀 Pipeline Execution Stack")
    pipeline_stack = st.selectbox(
        "Pipeline Option",
        [
            "Pipeline Option 1 (Cloud Vision + Multimodal v1)",
            "Pipeline Option 2 (Gemini + Gemini Embedding 2)",
            "Pipeline Option 3 (Google Cloud Vision Product Search API)",
            "Pipeline Option 4 (Google Cloud Retail Search API)",
            "Pipeline Option 5 (Vertex AI Vector Search + Cloud Spanner)"
        ],
        key="pipeline_execution_option",
        index=0
    )
    
    st.markdown("---")
    st.markdown("### 💰 Cost Modeling Tweak")
    agent_region = st.selectbox("Model region for cost calculator", ["asia-south1 (Mumbai)", "us-central1 (Iowa)", "europe-west3 (Frankfurt)", "asia-east1 (Taiwan)"])
    agent_discount = st.slider("Discount percentage (%)", min_value=0, max_value=100, value=0)
    
    st.markdown("---")
    if st.button("🧹 Clear Chat History", key="btn_clear_chat"):
        st.session_state.chat_messages = []
        st.session_state.classic_search_results = None
        import uuid
        st.session_state.chat_session_id_option_1 = f"st_sess_opt1_{uuid.uuid4().hex[:6]}"
        st.session_state.chat_session_id_option_2 = f"st_sess_opt2_{uuid.uuid4().hex[:6]}"
        st.session_state.chat_session_id_option_3 = f"st_sess_opt3_{uuid.uuid4().hex[:6]}"
        st.session_state.chat_session_id_option_4 = f"st_sess_opt4_{uuid.uuid4().hex[:6]}"
        st.session_state.chat_session_id_option_5 = f"st_sess_opt5_{uuid.uuid4().hex[:6]}"
        st.rerun()

# Resolve active pipeline options
if "Option 1" in pipeline_stack:
    pipeline_option = "option_1"
elif "Option 2" in pipeline_stack:
    pipeline_option = "option_2"
elif "Option 3" in pipeline_stack:
    pipeline_option = "option_3"
elif "Option 4" in pipeline_stack:
    pipeline_option = "option_4"
else:
    pipeline_option = "option_5"

if pipeline_option == "option_1":
    active_session_id = st.session_state.chat_session_id_option_1
elif pipeline_option == "option_2":
    active_session_id = st.session_state.chat_session_id_option_2
elif pipeline_option == "option_3":
    active_session_id = st.session_state.chat_session_id_option_3
elif pipeline_option == "option_4":
    active_session_id = st.session_state.chat_session_id_option_4
else:
    active_session_id = st.session_state.chat_session_id_option_5

# Automatically sync active chat messages when user switches option
if "last_active_session_id" not in st.session_state or st.session_state.last_active_session_id != active_session_id:
    st.session_state.last_active_session_id = active_session_id
    try:
        resp = requests.get(f"{BACKEND_URL}/api/v1/agent/history", params={"session_id": active_session_id}, timeout=3)
        if resp.status_code == 200:
            st.session_state.chat_messages = resp.json().get("history", [])
        else:
            st.session_state.chat_messages = []
    except Exception as ex:
        print("Failed to sync session history on pipeline toggle:", ex)
        st.session_state.chat_messages = []

if tab_selected == "⚙️ Admin Catalog Portal":
    if "Option 1" in pipeline_stack:
        opt_desc = "Option 1 (Cloud Vision + Multimodal v1)"
    elif "Option 2" in pipeline_stack:
        opt_desc = "Option 2 (Gemini + Gemini Embedding 2)"
    elif "Option 3" in pipeline_stack:
        opt_desc = "Option 3 (Google Cloud Vision Product Search API)"
    elif "Option 4" in pipeline_stack:
        opt_desc = "Option 4 (Google Cloud Retail Search API)"
    else:
        opt_desc = "Option 5 (Vertex AI Vector Search + Cloud Spanner)"
    st.write(f"Manage the product catalog stored in Google Cloud Storage and indexed in AlloyDB Vector Search (Active Pipeline: **{opt_desc}**).")
    
    # 1. Fetch Stats from FastAPI Backend
    stats_url = f"{BACKEND_URL}/api/v1/admin/stats"
    try:
        stats_resp = requests.get(stats_url, params={"pipeline_option": pipeline_option}).json()
        gcs_count = stats_resp.get("gcs_raw_images", 0)
        db_count = stats_resp.get("db_indexed_items", 0)
    except Exception:
        gcs_count = "N/A"
        db_count = "N/A"
        
    col_stat1, col_stat2 = st.columns(2)
    with col_stat1:
        st.metric("Raw Images in GCS", gcs_count)
    with col_stat2:
        st.metric("Indexed Items in AlloyDB", db_count)
        
    st.markdown("---")
    st.markdown("### 📤 Upload New Catalog Images")
    
    if st.session_state.last_upload_status:
        col_status_msg, col_status_btn = st.columns([5, 1])
        with col_status_msg:
            st.info(st.session_state.last_upload_status)
        with col_status_btn:
            if st.button("Dismiss ✕", key="btn_dismiss_upload_status", use_container_width=True):
                st.session_state.last_upload_status = None
                st.rerun()

    upload_tab1, upload_tab2 = st.tabs(["Individual Files", "Zipped Catalog Folder"])
    
    with upload_tab1:
        uploaded_files = st.file_uploader(
            "Select product images to add to the catalog (JPG, JPEG, PNG)",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
            key="files_uploader"
        )
        
        if uploaded_files:
            if st.button("Upload to Google Cloud Storage", key="btn_files_upload"):
                from google.cloud import storage
                try:
                    storage_client = storage.Client()
                    bucket = storage_client.bucket("ecommerce-image-search-catalog-darktorch")
                    
                    success_count = 0
                    for uploaded_file in uploaded_files:
                        blob_name = f"raw_images/{uploaded_file.name}"
                        blob = bucket.blob(blob_name)
                        blob.upload_from_file(uploaded_file, content_type=uploaded_file.type)
                        success_count += 1
                        
                    st.session_state.last_upload_status = f"Successfully uploaded {success_count} files to GCS!"
                    st.rerun()
                except Exception as e:
                    st.error(f"Upload failed: {str(e)}")
                    
    with upload_tab2:
        uploaded_zip = st.file_uploader(
            "Upload a Zipped Catalog folder (will extract recursively preserving folders)",
            type=["zip"],
            accept_multiple_files=False,
            key="zip_uploader"
        )
        
        if uploaded_zip is not None:
            if st.button("Extract and Upload Zip recursively", key="btn_zip_upload"):
                import zipfile
                import tempfile
                from google.cloud import storage
                try:
                    storage_client = storage.Client()
                    bucket = storage_client.bucket("ecommerce-image-search-catalog-darktorch")
                    
                    with tempfile.TemporaryDirectory() as tmpdir:
                        zip_path = os.path.join(tmpdir, "catalog.zip")
                        with open(zip_path, "wb") as f:
                            f.write(uploaded_zip.getbuffer())
                        
                        # Extract
                        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                            zip_ref.extractall(tmpdir)
                        
                        # Find all image paths
                        image_files = []
                        for root, dirs, files in os.walk(tmpdir):
                            for file in files:
                                if file.lower().endswith(('.jpg', '.jpeg', '.png')):
                                    image_files.append(os.path.join(root, file))
                        
                        total_files = len(image_files)
                        if total_files == 0:
                            st.warning("No images found in the zip folder.")
                            success_count = 0
                        else:
                            success_count = 0
                            progress_bar = st.progress(0)
                            status_text = st.empty()
                            
                            for i, local_file_path in enumerate(image_files):
                                rel_path = os.path.relpath(local_file_path, tmpdir)
                                blob_name = f"raw_images/{rel_path}"
                                blob = bucket.blob(blob_name)
                                blob.upload_from_filename(local_file_path)
                                success_count += 1
                                
                                # Update progress bar
                                progress = (i + 1) / total_files
                                progress_bar.progress(progress)
                                status_text.text(f"Uploading image {i+1} of {total_files} ({rel_path})...")
                                
                            status_text.empty()
                            st.session_state.last_upload_status = f"Successfully extracted and uploaded {success_count} images recursively!"
                    st.rerun()
                except Exception as e:
                    st.error(f"Zip extraction/upload failed: {str(e)}")
                
    st.markdown("---")
    if "Option 1" in pipeline_stack:
        opt_desc = "Option 1 (Cloud Vision + Multimodal v1)"
    elif "Option 2" in pipeline_stack:
        opt_desc = "Option 2 (Gemini + Gemini Embedding 2)"
    elif "Option 3" in pipeline_stack:
        opt_desc = "Option 3 (Google Cloud Vision Product Search API)"
    elif "Option 4" in pipeline_stack:
        opt_desc = "Option 4 (Google Cloud Retail Search API)"
    else:
        opt_desc = "Option 5 (Vertex AI Vector Search + Cloud Spanner)"
    st.write(f"Trigger the ingestion pipeline for **{opt_desc}** to process all raw GCS images.")
    
    if st.button("Run Ingestion Pipeline"):
        with st.spinner(f"Processing {opt_desc} catalog ingestion... This may take a few moments."):
            ingest_url = f"{BACKEND_URL}/api/v1/admin/ingest"
            try:
                payload = {"pipeline_option": pipeline_option}
                resp = requests.post(ingest_url, json=payload, timeout=300).json()
                if resp.get("status") == "success":
                    st.session_state.last_ingestion_log = resp.get("output", "")
                    st.rerun()
                else:
                    st.error(f"Pipeline failed: {resp.get('message', 'Unknown error')}")
            except Exception as e:
                st.error(f"Connection failed: {str(e)}")

    if st.session_state.last_ingestion_log:
        st.markdown("#### 📄 Ingestion Job Output Logs:")
        st.text_area("", st.session_state.last_ingestion_log, height=300, key="ingestion_log_viewer")
        if st.button("Dismiss Logs ✕", key="btn_clear_ingestion_log"):
            st.session_state.last_ingestion_log = None
            st.rerun()
            
    st.stop()

if tab_selected == "💰 Cost Calculator":
    st.markdown("## 💰 Infrastructure & Pipeline Cost Calculator")
    st.write("Model your GCS, AlloyDB, Cloud Run, Redis Cache, and AI/Vertex API consumption costs dynamically based on query volume and enterprise discounts.")
    
    import pandas as pd
    
    # Regional Pricing Mapping (asia-south1 Mumbai defaults)
    REGIONAL_PRICING = {
        "asia-south1 (Mumbai)": {
            "alloydb_base": 185.00,
            "gcs_storage": 0.023,
            "cloud_run_req": 0.000018,
            "notes": "Default region (Mumbai). All services fully supported."
        },
        "us-central1 (Iowa)": {
            "alloydb_base": 165.00,
            "gcs_storage": 0.020,
            "cloud_run_req": 0.000015,
            "notes": "Lowest cost base region. Full service support."
        },
        "europe-west3 (Frankfurt)": {
            "alloydb_base": 195.00,
            "gcs_storage": 0.023,
            "cloud_run_req": 0.000019,
            "notes": "European region. Full service support."
        },
        "asia-east1 (Taiwan)": {
            "alloydb_base": 175.00,
            "gcs_storage": 0.022,
            "cloud_run_req": 0.000017,
            "notes": "Alternative Asia region. Full service support."
        }
    }
    
    selected_region = st.selectbox("Google Cloud Deployment Region", list(REGIONAL_PRICING.keys()), index=0)
    pricing = REGIONAL_PRICING[selected_region]
    
    # Constants for pricing formulas
    GCS_STORAGE_COST = pricing["gcs_storage"]
    GCS_CLASS_A_COST = 0.005 / 1000  # per 1000 uploads
    GCS_CLASS_B_COST = 0.0004 / 1000  # per 1000 downloads
    run_req_unit_cost = pricing["cloud_run_req"]
    
    st.info(f"📍 **Region Notes**: {pricing['notes']}")
    
    st.markdown("### 🔀 Select Pipeline to Model")
    calc_pipeline = st.selectbox(
        "Pricing Stack Option",
        [
            "Pipeline Option 1 (Cloud Vision + Multimodal v1)",
            "Pipeline Option 2 (Gemini + Gemini Embedding 2)",
            "Pipeline Option 3 (Google Cloud Vision Product Search API)",
            "Pipeline Option 4 (Google Cloud Retail Search API)",
            "Pipeline Option 5 (Vertex AI Vector Search + Cloud Spanner)"
        ],
        key="calculator_pipeline_selection",
        index=0
    )
    is_option_1 = "Option 1" in calc_pipeline
    is_option_2 = "Option 2" in calc_pipeline
    is_option_3 = "Option 3" in calc_pipeline
    is_option_4 = "Option 4" in calc_pipeline
    is_option_5 = "Option 5" in calc_pipeline
    
    st.markdown("### 📊 Cost Modeling Variables")
    col_var1, col_var2 = st.columns(2)
    with col_var1:
        daily_searches = st.number_input("Daily Visual Search Queries", min_value=0, value=1000, step=100)
        monthly_ingestions = st.number_input("Monthly Catalog Image Uploads / Updates", min_value=0, value=5000, step=500)
        catalog_storage_gb = st.number_input("Total Catalog Storage Size (GB)", min_value=0.0, value=10.0, step=1.0)
    with col_var2:
        alloydb_monthly_flat = st.number_input("AlloyDB Monthly Instance Cost (USD)", min_value=0.0, value=pricing["alloydb_base"], step=10.0)
        cloud_run_daily_base = st.number_input("Cloud Run Base Idle/Web traffic cost (USD/day)", min_value=0.0, value=0.50, step=0.1)
        discount_pct = st.slider("Global Unified Discount (%)", min_value=0, max_value=100, value=0, key="global_disc_slider")

    st.markdown("#### Custom Discounts per Service Group (%)")
    col_d1, col_d2, col_d3, col_d4 = st.columns(4)
    with col_d1:
        disc_vertex = st.slider("Vertex AI APIs", 0, 100, discount_pct, key="slider_v_custom")
    with col_d2:
        disc_compute = st.slider("Cloud Run Compute", 0, 100, discount_pct, key="slider_c_custom")
    with col_d3:
        disc_database = st.slider("AlloyDB Vector DB", 0, 100, discount_pct, key="slider_d_custom")
    with col_d4:
        disc_storage = st.slider("Google Cloud Storage", 0, 100, discount_pct, key="slider_s_custom")

    # Conversions
    searches_monthly = daily_searches * 30.4
    ingest_daily = monthly_ingestions / 30.4

    # 1. Bounding Box Segmentation / Object Detection
    if is_option_5:
        seg_unit_cost = 0.0
        seg_service_name = "YOLOv8 / SigLIP on GKE"
        seg_purpose = "Self-hosted object localization (Cost bundled in GKE nodes)"
    elif is_option_2:
        seg_unit_cost = 0.00007125
        seg_service_name = "Gemini 3.5 Flash (Segmentation)"
        seg_purpose = "Visual object detection & apparel segmentation (using Gemini API)"
    elif is_option_1:
        seg_unit_cost = 1.50 / 1000
        seg_service_name = "Vertex AI Vision API"
        seg_purpose = "Visual object detection & apparel segmentation (Vision API)"
    elif is_option_3:
        seg_unit_cost = 0.0
        seg_service_name = "Cloud Vision Product Search"
        seg_purpose = "Object detection is included inside search query fee"
    else:
        seg_unit_cost = 0.0
        seg_service_name = "Google Cloud Retail Search"
        seg_purpose = "Object detection is included inside search query fee"

    seg_daily_final = (daily_searches * seg_unit_cost) * (1 - disc_vertex / 100.0)
    seg_monthly_final = (searches_monthly * seg_unit_cost) * (1 - disc_vertex / 100.0)

    # 2. Vector Embeddings
    if is_option_5:
        embed_unit_cost = 0.000100
        embed_service_name = "Gemini Embedding v2 (768-dim MRL)"
        embed_purpose = "Compute truncated 768-dimension search & catalog vectors"
    elif is_option_2:
        embed_unit_cost = 0.000162
        embed_service_name = "Gemini Embedding v2"
        embed_purpose = "Compute 3072-dimension search & catalog vectors"
    elif is_option_1:
        embed_unit_cost = 0.001 / 1000
        embed_service_name = "Vertex AI Multimodal Embeddings"
        embed_purpose = "Compute 1408-dimension search & catalog vectors"
    elif is_option_3:
        embed_unit_cost = 0.10 / 100 / 30.4  # $0.10/100 images per month
        embed_service_name = "Cloud Vision Product Search Indexing"
        embed_purpose = "Managed catalog image index storage fee ($0.10/month per 100 images)"
    else:
        embed_unit_cost = 0.27 / 1000 / 30.4  # $0.27/1000 items per month
        embed_service_name = "Retail Search Catalog Ingestion"
        embed_purpose = "Managed product catalog index storage fee ($0.27/month per 1,000 items)"

    if is_option_3 or is_option_4:
        catalog_items_vol = monthly_ingestions
        embed_daily_final = (catalog_items_vol * embed_unit_cost) * (1 - disc_vertex / 100.0)
        embed_monthly_final = (catalog_items_vol * embed_unit_cost * 30.4) * (1 - disc_vertex / 100.0)
    else:
        embed_daily_vol = daily_searches + ingest_daily
        embed_monthly_vol = searches_monthly + monthly_ingestions
        embed_daily_final = (embed_daily_vol * embed_unit_cost) * (1 - disc_vertex / 100.0)
        embed_monthly_final = (embed_monthly_vol * embed_unit_cost) * (1 - disc_vertex / 100.0)

    # 3. Search API / Gemini Turn Pricing
    if is_option_5:
        gemini_daily_final = 0.0
        gemini_monthly_final = 0.0
        gemini_label = "Vertex AI ScaNN Search Engine"
        gemini_purpose = "Visual search matching query fee (Cost bundled in GKE/ScaNN flat fee)"
        gemini_volume = f"{daily_searches:,.0f} queries/day"
    elif is_option_3:
        search_api_unit_cost = 4.50 / 1000
        gemini_daily_final = (daily_searches * search_api_unit_cost) * (1 - disc_vertex / 100.0)
        gemini_monthly_final = (searches_monthly * search_api_unit_cost) * (1 - disc_vertex / 100.0)
        gemini_label = "Google Cloud Vision Product Search API"
        gemini_purpose = "Managed visual search matching query fee ($4.50 per 1,000 queries)"
        gemini_volume = f"{daily_searches:,.0f} queries/day"
    elif is_option_4:
        search_api_unit_cost = 2.50 / 1000
        gemini_daily_final = (daily_searches * search_api_unit_cost) * (1 - disc_vertex / 100.0)
        gemini_monthly_final = (searches_monthly * search_api_unit_cost) * (1 - disc_vertex / 100.0)
        gemini_label = "Google Cloud Retail Search API"
        gemini_purpose = "Managed retail catalog search matching query fee ($2.50 per 1,000 queries)"
        gemini_volume = f"{daily_searches:,.0f} queries/day"
    else:
        gemini_enrich_unit_cost = 0.0000725
        gemini_enrich_daily = ingest_daily * gemini_enrich_unit_cost
        gemini_enrich_monthly = monthly_ingestions * gemini_enrich_unit_cost
        gemini_chat_unit_cost = 0.0002 * 1.5
        gemini_chat_daily = daily_searches * gemini_chat_unit_cost
        gemini_chat_monthly = searches_monthly * gemini_chat_unit_cost
        gemini_daily_final = (gemini_enrich_daily + gemini_chat_daily) * (1 - disc_vertex / 100.0)
        gemini_monthly_final = (gemini_enrich_monthly + gemini_chat_monthly) * (1 - disc_vertex / 100.0)
        gemini_label = "Gemini 3.5 Flash (Enrichment & Agent)"
        gemini_purpose = "Catalog metadata enrichment + conversational stylist agent chat turns"
        gemini_volume = f"{ingest_daily:,.1f} enriches/day + {(daily_searches * 1.5):,.0f} chat turns/day"

    # 4. Cloud Run (Serverless Compute)
    run_daily_raw = (daily_searches * run_req_unit_cost) + cloud_run_daily_base
    run_monthly_raw = (searches_monthly * run_req_unit_cost) + (cloud_run_daily_base * 30.4)
    run_daily_final = run_daily_raw * (1 - disc_compute / 100.0)
    run_monthly_final = run_monthly_raw * (1 - disc_compute / 100.0)

    # 5. Google Cloud Storage (GCS)
    gcs_storage_monthly_raw = catalog_storage_gb * GCS_STORAGE_COST
    gcs_storage_daily_raw = gcs_storage_monthly_raw / 30.4
    gcs_ops_monthly_raw = (monthly_ingestions * GCS_CLASS_A_COST) + (searches_monthly * 2 * GCS_CLASS_B_COST)
    gcs_ops_daily_raw = gcs_ops_monthly_raw / 30.4
    gcs_daily_final = (gcs_storage_daily_raw + gcs_ops_daily_raw) * (1 - disc_storage / 100.0)
    gcs_monthly_final = (gcs_storage_monthly_raw + gcs_ops_monthly_raw) * (1 - disc_storage / 100.0)

    # 6. AlloyDB / Spanner (Vector / Metadata Database)
    if is_option_3 or is_option_4:
        alloydb_monthly_final = 0.0
        alloydb_daily_final = 0.0
        db_service_name = "AlloyDB Vector Database"
        db_purpose = "PostgreSQL database instance + pgvector visual matching storage"
    elif is_option_5:
        alloydb_monthly_final = 18000.0 * (1 - disc_database / 100.0)
        alloydb_daily_final = (18000.0 / 30.4) * (1 - disc_database / 100.0)
        db_service_name = "Google Cloud Spanner Database"
        db_purpose = "Multi-region database hosting Shadow Catalog Metadata replica"
    else:
        alloydb_monthly_final = alloydb_monthly_flat * (1 - disc_database / 100.0)
        alloydb_daily_final = (alloydb_monthly_flat / 30.4) * (1 - disc_database / 100.0)
        db_service_name = "AlloyDB Vector Database"
        db_purpose = "PostgreSQL database instance + pgvector visual matching storage"

    # 7. Memorystore for Redis / ScaNN Indexing
    if is_option_3 or is_option_4:
        redis_monthly_final = 0.0
        redis_daily_final = 0.0
        cache_service_name = "Memorystore for Redis Cache"
        cache_purpose = "Semantic vector cache & exact query database cache"
    elif is_option_5:
        redis_monthly_final = 16800.0 * (1 - disc_database / 100.0)
        redis_daily_final = (16800.0 / 30.4) * (1 - disc_database / 100.0)
        cache_service_name = "Vertex AI Vector Search (ScaNN)"
        cache_purpose = "High-concurrency 768-dim ScaNN index matching ($4.8k storage + $12k GKE)"
    else:
        redis_monthly_flat = 10.00  # Basic Tier 1GB Instance
        redis_monthly_final = redis_monthly_flat * (1 - disc_database / 100.0)
        redis_daily_final = (redis_monthly_flat / 30.4) * (1 - disc_database / 100.0)
        cache_service_name = "Memorystore for Redis Cache"
        cache_purpose = "Semantic vector cache & exact query database cache"

    # Compile Table data
    cost_data = [
        {
            "Service Name": seg_service_name,
            "Purpose": seg_purpose,
            "Volume": f"{daily_searches:,.0f} queries/day" if (is_option_1 or is_option_2) else "Included",
            "Discount %": f"{disc_vertex}%",
            "Daily Cost (USD)": f"${seg_daily_final:.4f}",
            "Monthly Cost (USD)": f"${seg_monthly_final:.2f}"
        },
        {
            "Service Name": embed_service_name,
            "Purpose": embed_purpose,
            "Volume": f"{(daily_searches + ingest_daily):,.0f} ops/day" if (is_option_1 or is_option_2 or is_option_5) else f"{catalog_items_vol:,.0f} index items",
            "Discount %": f"{disc_vertex}%",
            "Daily Cost (USD)": f"${embed_daily_final:.4f}",
            "Monthly Cost (USD)": f"${embed_monthly_final:.2f}"
        },
        {
            "Service Name": gemini_label,
            "Purpose": gemini_purpose,
            "Volume": gemini_volume,
            "Discount %": f"{disc_vertex}%",
            "Daily Cost (USD)": f"${gemini_daily_final:.4f}",
            "Monthly Cost (USD)": f"${gemini_monthly_final:.2f}"
        },
        {
            "Service Name": "Google Cloud Run",
            "Purpose": "Backend API Server + Streamlit Web UI hosting",
            "Volume": f"{daily_searches:,.0f} searches/day",
            "Discount %": f"{disc_compute}%",
            "Daily Cost (USD)": f"${run_daily_final:.4f}",
            "Monthly Cost (USD)": f"${run_monthly_final:.2f}"
        },
        {
            "Service Name": "Google Cloud Storage (GCS)",
            "Purpose": "Catalog storage + raw image uploads hosting",
            "Volume": f"{catalog_storage_gb:.1f} GB stored",
            "Discount %": f"{disc_storage}%",
            "Daily Cost (USD)": f"${gcs_daily_final:.4f}",
            "Monthly Cost (USD)": f"${gcs_monthly_final:.2f}"
        },
        {
            "Service Name": db_service_name,
            "Purpose": db_purpose,
            "Volume": "Continuous Instance",
            "Discount %": f"{disc_database}%",
            "Daily Cost (USD)": f"${alloydb_daily_final:.4f}",
            "Monthly Cost (USD)": f"${alloydb_monthly_final:.2f}"
        },
        {
            "Service Name": cache_service_name,
            "Purpose": cache_purpose,
            "Volume": "Continuous Instance",
            "Discount %": f"{disc_database}%",
            "Daily Cost (USD)": f"${redis_daily_final:.4f}",
            "Monthly Cost (USD)": f"${redis_monthly_final:.2f}"
        },
        {
            "Service Name": "Local Workspace Backups",
            "Purpose": "Codebase snapshot storage (Local & GCS backups)",
            "Volume": "Continuous",
            "Discount %": "0%",
            "Daily Cost (USD)": "$0.0000",
            "Monthly Cost (USD)": "$0.00"
        }
    ]

    df_cost = pd.DataFrame(cost_data)
    
    st.markdown("### 💰 Component Price Breakdown")
    st.table(df_cost)

    # Totals
    total_daily = (seg_daily_final + embed_daily_final + gemini_daily_final + 
                   run_daily_final + gcs_daily_final + alloydb_daily_final + redis_daily_final)
    total_monthly = (seg_monthly_final + embed_monthly_final + gemini_monthly_final + 
                     run_monthly_final + gcs_monthly_final + alloydb_monthly_final + redis_monthly_final)

    st.markdown("---")
    col_tot1, col_tot2 = st.columns(2)
    with col_tot1:
        st.metric("Total Estimated Daily Cost", f"${total_daily:.2f}")
    with col_tot2:
        st.metric("Total Estimated Monthly Cost", f"${total_monthly:.2f}")
        
    st.info("💡 Note: Calculations include a free tier estimation where applicable, and base costs assume a standard regional pricing model for GCP.")
    st.stop()


# Layout splits
col1, col2 = st.columns([1, 1], gap="large")



with col1:
    st.markdown("### 📸 Step 1: Upload Query Image")
    uploaded_file = st.file_uploader("Choose an apparel image...", type=["jpg", "jpeg", "png"])
    
    if uploaded_file is not None:
        # Check if it's a new file upload or if the pipeline option changed
        pipeline_changed = ("last_pipeline_option" not in st.session_state or 
                            st.session_state.last_pipeline_option != pipeline_option)
        
        if st.session_state.uploaded_file_name != uploaded_file.name or pipeline_changed:
            st.session_state.uploaded_file_name = uploaded_file.name
            st.session_state.last_pipeline_option = pipeline_option
            st.session_state.segmentations = None
            
        if st.session_state.segmentations is None:
            # Read image bytes and convert to base64
            img_bytes = uploaded_file.read()
            st.session_state.image_base64 = base64.b64encode(img_bytes).decode()
            
            # Call Backend for segmentation
            with st.spinner("Analyzing image layers (AI Segmentation)..."):
                try:
                    payload = {
                        "image_base64": st.session_state.image_base64,
                        "pipeline_option": pipeline_option
                    }
                    response = requests.post(f"{BACKEND_URL}/api/v1/search/segment", json=payload)
                    if response.status_code == 200:
                        st.session_state.segmentations = response.json().get("detections", [])
                    else:
                        st.error(f"Failed to segment image: {response.text}")
                        st.session_state.segmentations = []
                except Exception as e:
                    st.error(f"Error connecting to backend: {str(e)}")
                    st.session_state.segmentations = []

        # Display raw image and selected overlay box
        img = Image.open(uploaded_file).convert("RGB")
        width, height = img.size
        
        st.markdown("### 🎯 Step 2: Crop Bounding Box")
        
        if st.session_state.segmentations:
            detection_labels = []
            for i, det in enumerate(st.session_state.segmentations):
                detection_labels.append(f"Item #{i+1}: {det['object_label']} ({det['confidence']:.1%})")
            
            detection_labels.append("Entire Image")
            
            selected_option = st.selectbox(
                "Select a detected object to crop and search:",
                options=detection_labels
            )
            
            # Render bounding boxes on image
            overlay_img = img.copy()
            draw = ImageDraw.Draw(overlay_img)
            
            selected_index = -1
            if selected_option != "Entire Image":
                selected_index = detection_labels.index(selected_option)
            
            for i, det in enumerate(st.session_state.segmentations):
                box = det["bounding_box"]
                x_min = int(box["x_min"] * width)
                y_min = int(box["y_min"] * height)
                x_max = int(box["x_max"] * width)
                y_max = int(box["y_max"] * height)
                
                color = "#ff3f6c" if i == selected_index else "#9ca3af"
                width_size = 4 if i == selected_index else 2
                draw.rectangle([x_min, y_min, x_max, y_max], outline=color, width=width_size)
                draw.text((x_min + 5, y_min + 5), f"Item #{i+1}: {det['object_label']}", fill=color)

            st.image(overlay_img, caption="AI Object Boundary Overlay", use_container_width=True)
            
        else:
            st.warning("No apparel objects detected. Searching over the entire image instead.")
            st.image(img, caption="Uploaded Image", use_container_width=True)
            selected_option = "Entire Image"

with col2:
    if st.session_state.app_view_mode == "Interactive Chat Stylist":
        st.markdown("### 💬 Chat with Personal Shopping Assistant")
        
        # Visual Chat message thread
        chat_container = st.container(height=500)
        with chat_container:
            if not st.session_state.chat_messages:
                st.markdown("""
                👋 **Welcome to ZiWan AI Stylist!**
                I am your personal shopping assistant powered by Gemini 3.1 Pro Preview and Google ADK 2.0.
                
                You can:
                - **Upload an image** on the left and ask me to find it or match it.
                - Ask me to filter by price, color, or brand (e.g. *"Show me dresses under ₹2000"*).
                - Ask administrative actions (e.g. *"How many items are indexed in our database?"*).
                - Run billing estimates (e.g. *"Estimate our infrastructure cost"*).
                """)
                
            for msg in st.session_state.chat_messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["text"])
                    if msg.get("search_results"):
                        results = msg["search_results"]
                        r_cols = st.columns(len(results))
                        for r_idx, result in enumerate(results):
                            with r_cols[r_idx]:
                                sku = result.get("sku")
                                score = result.get("similarity_score")
                                img_url = result.get("image_url")
                                meta = result.get("catalog_metadata", {})
                                st.markdown(f"""
                                <div class="product-card">
                                    <img src="{img_url}" style="width: 100%; border-radius: 8px; max-height: 120px; object-fit: cover;" />
                                    <div class="product-brand" style="font-size:0.75rem;">{meta.get('brand', 'ZiWan')}</div>
                                    <div class="product-title" style="font-size:0.8rem; height: 35px; overflow: hidden;">{meta.get('category', 'Apparel')} ({sku})</div>
                                    <div class="product-price" style="font-size:0.95rem; font-weight:700;">₹{meta.get('price', 999)}</div>
                                    <div class="product-score" style="font-size:0.7rem;">Score: {score:.3f}</div>
                                </div>
                                """, unsafe_allow_html=True)
                                
        # Chat Input Box
        user_query = st.chat_input("Ask me about apparel, styling, databases, or costs...")
        
        if user_query:
            # Determine cropped image base64 if query is visual
            cropped_base64 = None
            if uploaded_file is not None:
                cropped_base64 = st.session_state.image_base64
                if st.session_state.segmentations and selected_option != "Entire Image":
                    temp_labels = [f"Item #{i+1}: {det['object_label']} ({det['confidence']:.1%})" for i, det in enumerate(st.session_state.segmentations)]
                    selected_index = temp_labels.index(selected_option)
                    box = st.session_state.segmentations[selected_index]["bounding_box"]
                    
                    # Crop logic
                    x_min = int(box["x_min"] * width)
                    y_min = int(box["y_min"] * height)
                    x_max = int(box["x_max"] * width)
                    y_max = int(box["y_max"] * height)
                    
                    cropped_img = img.crop((x_min, y_min, x_max, y_max))
                    buffered = io.BytesIO()
                    cropped_img.save(buffered, format="JPEG")
                    cropped_base64 = base64.b64encode(buffered.getvalue()).decode()
            
            # Append user message to state
            st.session_state.chat_messages.append({"role": "user", "text": user_query})
            
            # Call Backend chat agent with thinking spinner
            with st.spinner("Assistant is thinking..."):
                try:
                    # Format chat history to send to backend agent
                    formatted_history = []
                    for msg in st.session_state.chat_messages[:-1]: # exclude the latest
                        formatted_history.append({"role": msg["role"], "text": msg["text"]})
                        
                    payload = {
                        "session_id": active_session_id,
                        "user_message": user_query,
                        "image_base64": cropped_base64,
                        "chat_history": formatted_history,
                        "top_k": top_k,
                        "pipeline_option": pipeline_option
                    }
                    
                    response = requests.post(f"{BACKEND_URL}/api/v1/agent/chat", json=payload)
                    if response.status_code == 200:
                        resp_data = response.json()
                        agent_reply = resp_data.get("agent_reply", "")
                        search_results = resp_data.get("search_results", [])
                        
                        st.session_state.chat_messages.append({
                            "role": "assistant",
                            "text": agent_reply,
                            "search_results": search_results
                        })
                    else:
                        st.session_state.chat_messages.append({
                            "role": "assistant",
                            "text": f"Error: The agent backend returned status {response.status_code}: {response.text}"
                        })
                except Exception as ex:
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "text": f"Error: Connection to visual search agent backend failed. Details: {str(ex)}"
                    })
                    
            st.rerun()
            
    else:
        st.markdown("### 🔍 Direct Visual Search (Classic Mode)")
        st.write("Crop your item on the left and click Search to query the database catalog directly.")
        
        text_modifier = st.text_input("Optional search text modifier (e.g. 'cotton', 'blue'):", key="classic_text_modifier")
        
        if st.button("🔍 Search Catalog", use_container_width=True, key="btn_classic_search"):
            if uploaded_file is None:
                st.warning("Please upload an image first!")
            else:
                # Crop logic
                cropped_base64 = st.session_state.image_base64
                if st.session_state.segmentations and selected_option != "Entire Image":
                    temp_labels = [f"Item #{i+1}: {det['object_label']} ({det['confidence']:.1%})" for i, det in enumerate(st.session_state.segmentations)]
                    selected_index = temp_labels.index(selected_option)
                    box = st.session_state.segmentations[selected_index]["bounding_box"]
                    
                    x_min = int(box["x_min"] * width)
                    y_min = int(box["y_min"] * height)
                    x_max = int(box["x_max"] * width)
                    y_max = int(box["y_max"] * height)
                    
                    cropped_img = img.crop((x_min, y_min, x_max, y_max))
                    buffered = io.BytesIO()
                    cropped_img.save(buffered, format="JPEG")
                    cropped_base64 = base64.b64encode(buffered.getvalue()).decode()
                
                with st.spinner("Searching catalog..."):
                    try:
                        payload = {
                            "image_base64": cropped_base64,
                            "text_modifier": text_modifier,
                            "top_k": top_k,
                            "pipeline_option": pipeline_option,
                            "session_id": active_session_id
                        }
                        response = requests.post(f"{BACKEND_URL}/api/v1/search/multimodal", json=payload)
                        if response.status_code == 200:
                            st.session_state.classic_search_results = response.json().get("results", [])
                        else:
                            st.error(f"Search failed: {response.text}")
                            st.session_state.classic_search_results = None
                    except Exception as e:
                        st.error(f"Failed to connect to search service: {e}")
                        st.session_state.classic_search_results = None
                        
        # Render Classic Search Results
        results = st.session_state.get("classic_search_results")
        if results:
            st.markdown(f"#### 🛍️ Matches Found ({len(results)} items):")
            for r_idx in range(0, len(results), 2):
                row_cols = st.columns(2)
                for offset in range(2):
                    item_idx = r_idx + offset
                    if item_idx < len(results):
                        res = results[item_idx]
                        with row_cols[offset]:
                            sku = res.get("sku")
                            score = res.get("similarity_score")
                            img_url = res.get("image_url")
                            meta = res.get("catalog_metadata", {})
                            st.markdown(f"""
                            <div class="product-card" style="padding:10px; margin-bottom:15px; border:1px solid rgba(212,175,55,0.15); border-radius:8px;">
                                <img src="{img_url}" style="width: 100%; border-radius: 8px; max-height: 160px; object-fit: cover;" />
                                <div class="product-brand" style="font-size:0.8rem; margin-top:4px; font-weight:bold;">{meta.get('brand', 'ZiWan')}</div>
                                <div class="product-title" style="font-size:0.85rem; height: 35px; overflow: hidden; color:#888;">{meta.get('category', 'Apparel')} ({sku})</div>
                                <div class="product-price" style="font-size:1.0rem; font-weight:700; color: #d4af37;">₹{meta.get('price', 0.0):,.1f}</div>
                                <div class="product-score" style="font-size:0.75rem; color:#888;">Match Score: {score:.1%}</div>
                            </div>
                            """, unsafe_allow_html=True)
        elif results is not None:
            st.info("No matching items found in database catalog for this crop.")

    st.markdown("---")
    st.markdown("### 📦 Browse Mock Catalog Dataset (7 Items)")
    st.write("These are the items pre-indexed in ZiWan Fashion Search's visual search catalog for this PoC:")

    catalog_items = [
        {"name": "Mango Summer Dress", "brand": "Mango", "price": "₹2,499", "category": "Dress", "file": "mango_dress.jpg"},
        {"name": "Roadster Casual Shirt", "brand": "Roadster", "price": "₹1,299", "category": "Topwear", "file": "roadster_shirt.jpg"},
        {"name": "H&M Chino Chinos", "brand": "H&M", "price": "₹1,999", "category": "Bottomwear", "file": "hm_trousers.jpg"},
        {"name": "Denim Classic Jacket", "brand": "Denim", "price": "₹3,499", "category": "Topwear", "file": "denim_jacket.jpg"},
        {"name": "Black Leather Jacket", "brand": "Leather Co.", "price": "₹5,999", "category": "Topwear", "file": "leather_jacket.jpg"},
        {"name": "White Classic Sneakers", "brand": "Sneakers", "price": "₹2,999", "category": "Bottomwear", "file": "white_sneakers.jpg"},
        {"name": "Floral Summer Skirt", "brand": "Flora", "price": "₹1,799", "category": "Bottomwear/Dress", "file": "floral_skirt.jpg"}
    ]

    cat_cols = st.columns(7)
    for idx, item in enumerate(catalog_items):
        with cat_cols[idx]:
            img_url = f"{BACKEND_URL}/static/{item['file']}"
            st.markdown(f"""
            <div class="product-card" style="padding: 10px; margin-bottom: 10px;">
                <img src="{img_url}" style="width: 100%; border-radius: 6px; max-height: 120px; object-fit: cover;" />
                <div class="product-brand" style="font-size: 0.75rem; margin-top: 4px;">{item['brand']}</div>
                <div class="product-title" style="font-size: 0.8rem; margin: 2px 0;">{item['name']}</div>
                <div class="product-price" style="font-size: 0.9rem; color: #ff3f6c;">{item['price']}</div>
            </div>
            """, unsafe_allow_html=True)
