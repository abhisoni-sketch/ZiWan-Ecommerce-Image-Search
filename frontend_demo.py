import os
os.environ["GOOGLE_API_USE_CLIENT_CERTIFICATE"] = "false"

import streamlit as st

# Disable pyopenssl to prevent connection context reuse errors in urllib3/requests
try:
    import urllib3.contrib.pyopenssl
    urllib3.contrib.pyopenssl.extract_from_urllib3()
except Exception:
    pass

# Define pages with custom titles and icons
stylist_page = st.Page("pages/01_Personal_Stylist.py", title="ZiWan - Personal Stylist", icon="💬", default=True)
search_page = st.Page("pages/02_Visual_Search.py", title="Visual Search Platform", icon="🔍")

# Run navigation router
pg = st.navigation([stylist_page, search_page])
pg.run()
