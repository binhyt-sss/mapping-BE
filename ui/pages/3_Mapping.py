"""OCR mapping viewer and editor."""
from __future__ import annotations

import streamlit as st

from utils.api_client import api_client

# Page config
st.set_page_config(
    page_title="OCR Mapping Viewer",
    page_icon=":card_index:",
    layout="wide",
)

# Simple wide layout
st.markdown(
    """
<style>
    .block-container {
        max-width: 1200px !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }
</style>
""",
    unsafe_allow_html=True,
)


def init_state() -> None:
    """Ensure session state keys exist."""
    if "mappings_data" not in st.session_state:
        st.session_state.mappings_data = []
    if "mappings_count" not in st.session_state:
        st.session_state.mappings_count = 0
    if "mappings_loaded" not in st.session_state:
        st.session_state.mappings_loaded = False


def normalize_mappings(payload):
    """Return mapping list and count from API payload."""
    if isinstance(payload, dict):
        if "mappings" in payload:
            items = payload.get("mappings") or []
            count = int(payload.get("count", len(items)))
        else:
            items = [{"ocr_code": key, "fcserial": value} for key, value in payload.items()]
            count = len(items)
    elif isinstance(payload, list):
        items = payload
        count = len(payload)
    else:
        items = []
        count = 0
    return items, count


def refresh_mappings(show_message: bool = False):
    """Load mappings from API and store in session."""
    try:
        raw = api_client.list_mappings()
        items, count = normalize_mappings(raw)
        st.session_state.mappings_data = items
        st.session_state.mappings_count = count
        st.session_state.mappings_loaded = True
        if show_message:
            st.toast(f"Loaded {count} mappings")
        return items
    except Exception as exc:
        st.error(f"Failed to load mappings: {exc}")
        return []


def filter_mappings(query: str):
    """Filter mappings by OCR code or FCSerial substring."""
    mappings = st.session_state.mappings_data
    if not query:
        return mappings

    q = query.lower()
    filtered = []
    for item in mappings:
        code = str(item.get("ocr_code", "")).lower()
        fcserial = str(item.get("fcserial", "")).lower()
        if q in code or q in fcserial:
            filtered.append(item)
    return filtered


# Main page
init_state()

st.title("OCR Mappings")
st.caption("View and manage OCR code to FCSerial mappings.")
st.markdown("---")

# Sidebar actions
with st.sidebar:
    st.header("Actions")

    if st.button("Refresh mappings", use_container_width=True):
        refresh_mappings(show_message=True)
        st.rerun()

    search_query = st.text_input(
        "Search",
        placeholder="OCR code or FCSerial",
        key="mapping_search",
    )

    st.markdown("---")
    st.subheader("Danger zone")
    clear_confirm = st.checkbox("I understand this clears everything", value=False)
    clear_btn = st.button(
        "Clear all mappings",
        use_container_width=True,
        disabled=not clear_confirm,
    )
    if clear_btn:
        try:
            api_client.clear_mappings()
            st.success("All mappings cleared.")
            refresh_mappings()
            st.rerun()
        except Exception as exc:
            st.error(f"Failed to clear mappings: {exc}")

# Auto-load on first visit
if not st.session_state.mappings_loaded:
    refresh_mappings()

# Summary
col_left, col_right = st.columns([2, 1])
with col_left:
    st.subheader("Current mappings")
with col_right:
    st.metric("Total mappings", st.session_state.mappings_count)

mappings_to_show = filter_mappings(search_query.strip())

if mappings_to_show:
    st.dataframe(
        mappings_to_show,
        use_container_width=True,
        hide_index=True,
        height=420,
    )
else:
    st.info("No mappings found.")

st.markdown("---")

# Add or update mapping
st.subheader("Add or update mapping")
with st.form("add_mapping_form"):
    col1, col2 = st.columns(2)
    with col1:
        new_ocr_code = st.text_input("OCR code", placeholder="e.g. 12345")
    with col2:
        new_fcserial = st.text_input("FCSerial", placeholder="e.g. FC001")

    submit_add = st.form_submit_button("Save mapping", type="primary")
    if submit_add:
        if not new_ocr_code or not new_fcserial:
            st.error("Both OCR code and FCSerial are required.")
        else:
            payload = [{
                "ocr_code": new_ocr_code.strip(),
                "fcserial": new_fcserial.strip(),
            }]
            try:
                api_client.upsert_mappings(payload)
                st.success(f"Saved mapping {new_ocr_code} -> {new_fcserial}")
                refresh_mappings()
                st.rerun()
            except Exception as exc:
                st.error(f"Failed to save mapping: {exc}")

# Bulk add/update
with st.expander("Bulk add or update"):
    st.write("Provide one mapping per line in the format: `OCR_CODE,FC_SERIAL`.")
    bulk_input = st.text_area(
        "Bulk input",
        placeholder="12345,FC001\n67890,FC002",
        height=140,
        key="bulk_mapping_input",
    )

    if st.button("Apply bulk update", key="bulk_update_btn"):
        lines = [line.strip() for line in bulk_input.splitlines() if line.strip()]
        parsed = []
        errors = []

        for idx, line in enumerate(lines, start=1):
            parts = [p.strip() for p in line.split(",") if p.strip()]
            if len(parts) != 2:
                errors.append(f"Line {idx} is invalid: '{line}'")
                continue
            parsed.append({"ocr_code": parts[0], "fcserial": parts[1]})

        if errors:
            st.error(" | ".join(errors))
        elif not parsed:
            st.warning("No valid mappings found to update.")
        else:
            try:
                api_client.upsert_mappings(parsed)
                st.success(f"Updated {len(parsed)} mappings.")
                refresh_mappings()
                st.rerun()
            except Exception as exc:
                st.error(f"Bulk update failed: {exc}")

st.markdown("---")

# Delete actions
st.subheader("Delete mappings")
col_code, col_fcserial = st.columns(2)

with col_code:
    with st.form("delete_by_code_form"):
        del_code = st.text_input("OCR code to delete", key="del_code_input")
        submit_del_code = st.form_submit_button("Delete by OCR code")
        if submit_del_code:
            if not del_code:
                st.error("OCR code is required.")
            else:
                try:
                    api_client.delete_mapping(del_code.strip())
                    st.success(f"Deleted mapping for OCR code {del_code}.")
                    refresh_mappings()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to delete mapping: {exc}")

with col_fcserial:
    with st.form("delete_by_fcserial_form"):
        del_fc = st.text_input("FCSerial to delete", key="del_fcserial_input")
        submit_del_fc = st.form_submit_button("Delete by FCSerial")
        if submit_del_fc:
            if not del_fc:
                st.error("FCSerial is required.")
            else:
                try:
                    api_client.delete_mappings_by_fcserial(del_fc.strip())
                    st.success(f"Deleted mappings pointing to FCSerial {del_fc}.")
                    refresh_mappings()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to delete by FCSerial: {exc}")
