import streamlit as st
import requests
import os

# Backend URL (adjust if needed)
BACKEND_URL = "https://htxwmmtjpu.ap-south-1.awsapprunner.com"

# All logs stored in ./logs/ directory
LOGS_DIR = "logs"

# Mapping between category and log file name
CATEGORY_FILES = {
    "MS": "msdata_log.txt",
    "GIS": "gisdata_log.txt",
    "GM": "gmdata_log.txt",
    "WebOps": "webops_log.txt",
    "Oracle": "oracle_log.txt",
    "Infra": "infra_log.txt",
    "CSP": "csp_log.txt",
    "iSmart": "ismart_large_log.log",
    "SolarWinds": "solarwinds_sql_large.txt"
}

# Streamlit page setup
st.set_page_config(layout="wide")
st.title("Monitoring Assistant")

# Create tabs
tabs = st.tabs(list(CATEGORY_FILES.keys()))

for idx, category in enumerate(CATEGORY_FILES.keys()):
    with tabs[idx]:
        st.subheader(f"{category} Log Analysis")

        log_file = os.path.join(LOGS_DIR, CATEGORY_FILES[category])
        st.write(f"📄 Log file: `{log_file}`")

        if not os.path.exists(log_file):
            st.error(f"❌ Log file not found: {log_file}")
            continue

        # Button to trigger backend call
        if st.button(f"Run {category} Analysis", key=category):
            with open(log_file, "rb") as f:
                files = {"file": (CATEGORY_FILES[category], f, "text/plain")}
                try:
                    response = requests.post(
                        f"{BACKEND_URL}/analyze/{category.lower()}",
                        files=files
                    )
                    if response.status_code == 200:
                        st.json(response.json())  # Pretty-print JSON
                    else:
                        st.error(f"⚠️ Error {response.status_code}: {response.text}")
                except Exception as e:
                    st.error(f"🚨 Request failed: {e}")
