import streamlit as st
import requests
import base64
import os
import uuid

# Define page configuration
st.set_page_config(
    page_title="ZiWan - Personal Stylist",
    page_icon="💬",
    layout="wide"
)

# Inject luxury fashion theme custom CSS with pulsing gold border for uploader
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600&family=Playfair+Display:ital,wght@0,400;0,600;1,400&display=swap');
    
    /* Main App Body Font */
    .stApp {
        font-family: 'Outfit', sans-serif;
    }
    
    /* Premium Serif headers in Gold color */
    h1, h2, h3, .main-title {
        font-family: 'Playfair Display', serif;
        color: #d4af37 !important;
        font-weight: 600;
        letter-spacing: 0.5px;
        text-align: center;
    }
    
    /* Elegant subtitle description */
    .subtitle-text {
        font-family: 'Outfit', sans-serif;
        color: #a0a0b0;
        font-size: 1.1rem;
        text-align: center;
        margin-bottom: 30px;
    }
    
    /* Gold Pulsing dashed box for file uploader widget */
    div[data-testid="stFileUploader"] {
        border: 2.5px dashed #d4af37 !important;
        border-radius: 12px !important;
        padding: 15px !important;
        background-color: rgba(212, 175, 55, 0.02) !important;
        animation: goldPulse 2.5s infinite ease-in-out !important;
        transition: all 0.3s ease;
    }
    @keyframes goldPulse {
        0% {
            border-color: rgba(212, 175, 55, 0.35);
            box-shadow: 0 0 5px rgba(212, 175, 55, 0.1);
        }
        50% {
            border-color: rgba(212, 175, 55, 0.95);
            box-shadow: 0 0 18px rgba(212, 175, 55, 0.45);
        }
        100% {
            border-color: rgba(212, 175, 55, 0.35);
            box-shadow: 0 0 5px rgba(212, 175, 55, 0.1);
        }
    }
    
    /* Custom image styling with subtle gold borders and hover zoom */
    .stImage img {
        border-radius: 8px !important;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2) !important;
        border: 1px solid rgba(212, 175, 55, 0.15) !important;
        transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1) !important;
    }
    .stImage img:hover {
        transform: scale(1.015) !important;
    }
    
    /* Message bubble styling */
    div[data-testid="stChatMessage"] {
        border-radius: 12px !important;
        border: 1px solid rgba(212, 175, 55, 0.12) !important;
        background-color: rgba(255, 255, 255, 0.015) !important;
        margin-bottom: 12px;
    }
    
    /* Chat Input styling */
    div[data-testid="stChatInput"] input {
        border: 1.5px solid rgba(212, 175, 55, 0.3) !important;
        border-radius: 8px !important;
    }
    
    /* Style Table headers */
    th {
        color: #d4af37 !important;
        font-weight: 600 !important;
    }
    </style>
    """,
    unsafe_allow_html=True
)

BACKEND_URL = os.environ.get("BACKEND_URL", "http://127.0.0.1:8002")

# Initialize Session ID persisted in URL query parameters
if "chat_session_id" not in st.session_state:
    query_params = st.query_params
    if "session_id" in query_params:
        st.session_state.chat_session_id = query_params["session_id"]
    else:
        st.session_state.chat_session_id = f"st_sess_{uuid.uuid4().hex[:8]}"
    st.query_params["session_id"] = st.session_state.chat_session_id

# Initialize uploader key to clear file_uploader programmatically
if "uploader_key_id" not in st.session_state:
    st.session_state.uploader_key_id = 0

# Initialize states
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
    # Load session history on startup
    try:
        resp = requests.get(f"{BACKEND_URL}/api/v1/agent/history", params={"session_id": st.session_state.chat_session_id}, timeout=3)
        if resp.status_code == 200:
            st.session_state.chat_messages = resp.json().get("history", [])
    except Exception as ex:
        st.warning("Could not restore past chat history from DB.")

# Initialize uploaded image state
if "chat_image_base64" not in st.session_state:
    st.session_state.chat_image_base64 = None
if "chat_uploaded_name" not in st.session_state:
    st.session_state.chat_uploaded_name = None

# Sidebar layout for settings
with st.sidebar:
    st.markdown("### 🛍️ Chat Settings")
    top_k = st.slider("Max Search Results", min_value=1, max_value=10, value=3, key="chat_top_k")
    
    st.markdown("---")
    if st.button("🧹 Clear Chat History", key="chat_btn_clear"):
        st.session_state.chat_messages = []
        st.session_state.chat_image_base64 = None
        st.session_state.chat_uploaded_name = None
        st.session_state.uploader_key_id += 1
        st.session_state.chat_session_id = f"st_sess_{uuid.uuid4().hex[:8]}"
        st.query_params["session_id"] = st.session_state.chat_session_id
        st.rerun()

# Centered layout structure: 1 focused column
_, center_col, _ = st.columns([1, 6, 1])

with center_col:
    st.markdown('<h1 class="main-title">💬 ZiWan — Personal Stylist</h1>', unsafe_allow_html=True)
    st.markdown(
        '<p class="subtitle-text">Welcome to your personal virtual stylist. Attach a photo below or type styling questions to begin your journey.</p>', 
        unsafe_allow_html=True
    )
    
    # 1. Image Attachment Box (Pulsing Gold Box)
    uploaded_file = st.file_uploader(
        "Attach an apparel image (JPG/PNG) to style or search...", 
        type=["jpg", "jpeg", "png"], 
        key=f"chat_file_uploader_{st.session_state.uploader_key_id}"
    )
    
    if uploaded_file is not None:
        if st.session_state.chat_uploaded_name != uploaded_file.name:
            st.session_state.chat_uploaded_name = uploaded_file.name
            img_bytes = uploaded_file.read()
            st.session_state.chat_image_base64 = base64.b64encode(img_bytes).decode()
            
        # Render local preview of attachment
        st.image(uploaded_file, caption="Image ready to send", use_container_width=True)
        
        # Attachment Actions
        col_img_send, col_img_clear = st.columns(2)
        with col_img_send:
            if st.button("📤 Send Image Only", use_container_width=True, key="btn_send_image_only"):
                # Send payload with empty message to let agent ask follow up questions
                payload = {
                    "session_id": st.session_state.chat_session_id,
                    "user_message": "",
                    "image_base64": st.session_state.chat_image_base64,
                    "chat_history": [{"role": m["role"], "text": m["text"]} for m in st.session_state.chat_messages],
                    "top_k": top_k
                }
                with st.spinner("Analyzing image..."):
                    try:
                        response = requests.post(f"{BACKEND_URL}/api/v1/agent/chat", json=payload)
                        if response.status_code == 200:
                            resp_data = response.json()
                            st.session_state.chat_messages.append({"role": "user", "text": "Uploaded a new image context."})
                            st.session_state.chat_messages.append({
                                "role": "assistant",
                                "text": resp_data.get("agent_reply", ""),
                                "search_results": resp_data.get("search_results", [])
                            })
                            # Reset attachment state
                            st.session_state.chat_image_base64 = None
                            st.session_state.chat_uploaded_name = None
                            st.session_state.uploader_key_id += 1
                            st.rerun()
                    except Exception as e:
                        st.error(f"Image analysis failed: {e}")
        with col_img_clear:
            if st.button("🗑️ Remove Image", use_container_width=True, key="btn_remove_image"):
                st.session_state.chat_image_base64 = None
                st.session_state.chat_uploaded_name = None
                st.session_state.uploader_key_id += 1
                st.rerun()
    else:
        st.session_state.chat_image_base64 = None
        st.session_state.chat_uploaded_name = None

    st.markdown("---")
    
    # 2. Chat Feed (Conversations and recommendations)
    for msg in st.session_state.chat_messages:
        role = msg.get("role", "assistant")
        with st.chat_message(role):
            st.markdown(msg.get("text", ""))
            
            # Render visual catalog search results if returned
            results = msg.get("search_results", [])
            if results:
                st.markdown("#### 🛍️ Styled Recommendations:")
                cols = st.columns(len(results))
                for i, res in enumerate(results):
                    with cols[i]:
                        meta = res.get("catalog_metadata", {})
                        sku = res.get("sku")
                        image_url = res.get("image_url")
                        
                        st.image(image_url, use_container_width=True)
                        st.markdown(f"**{meta.get('brand', 'Designer')}**")
                        st.markdown(f"*{meta.get('category', 'Apparel')}*")
                        st.markdown(f"**₹{meta.get('price', 0.0):,.1f}**")
                        st.caption(f"Match: {res.get('similarity_score', 0.0):.1%}")
                        st.caption(f"SKU: `{sku}`")

    # 3. Chat input box at bottom
    user_query = st.chat_input("Ask about styling, matches, or query results...")
    
    if user_query:
        # Append user message
        st.session_state.chat_messages.append({"role": "user", "text": user_query})
        
        # Build API payload
        payload = {
            "session_id": st.session_state.chat_session_id,
            "user_message": user_query,
            "image_base64": st.session_state.chat_image_base64,
            "chat_history": [{"role": m["role"], "text": m["text"]} for m in st.session_state.chat_messages[:-1]],
            "top_k": top_k
        }
        
        with st.spinner("Stylist is typing..."):
            try:
                response = requests.post(f"{BACKEND_URL}/api/v1/agent/chat", json=payload)
                if response.status_code == 200:
                    resp_data = response.json()
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "text": resp_data.get("agent_reply", ""),
                        "search_results": resp_data.get("search_results", [])
                    })
                    # Clear attachment after sending message
                    if st.session_state.chat_image_base64:
                        st.session_state.chat_image_base64 = None
                        st.session_state.chat_uploaded_name = None
                        st.session_state.uploader_key_id += 1
                else:
                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "text": f"Error: Backend returned {response.status_code}: {response.text}"
                    })
            except Exception as e:
                st.session_state.chat_messages.append({
                    "role": "assistant",
                    "text": f"Connection error: {str(e)}"
                })
        
        st.rerun()
