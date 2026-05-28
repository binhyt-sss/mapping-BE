"""OCR Job Card Management - Home Page."""
import streamlit as st

st.set_page_config(
    page_title="OCR Management System",
    page_icon="📹",
    layout="wide"
)

st.title("📹 OCR Management System")

st.markdown("""
## Welcome to OCR Job Card Management

This system provides comprehensive management for OCR-based tracking:

### 📋 Available Tools

1. **Camera Controller** - Manage camera configurations
2. **Draw Zone Tool** - Configure detection zones visually
3. **Job Card OCR** - Manage OCR job cards and mappings (with **auto-reload**)
4. **Zone Tokens** - Manage ThingsBoard access tokens per zone

### 🔄 Auto-Reload Feature

The system now supports **hot reload** for job card changes:
- ✅ Create/update/delete job cards → Consumer reloads automatically
- ✅ Update OCR mappings → Consumer clears cache instantly
- ✅ No service restart needed!

### 📖 Navigation

Use the sidebar to navigate between different management pages.

---

### 💡 Quick Start

1. Configure cameras in **Camera Controller**
2. Draw detection zones in **Draw Zone Tool**
3. Add ThingsBoard tokens for zones in **Zone Tokens**
4. Manage job cards and mappings in **Job Card OCR**

All changes are applied in real-time via Redis Pub/Sub!
""")

st.sidebar.success("👆 Select a page above to get started")