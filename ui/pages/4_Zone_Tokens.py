"""Zone ThingsBoard Token Management UI."""
from __future__ import annotations

import streamlit as st

from utils.api_client import api_client

# Page config
st.set_page_config(
    page_title="Zone Token Management",
    page_icon="🔑",
    layout="wide",
)

st.title("🔑 Zone ThingsBoard Token Management")
st.markdown("---")

# Initialize session state
if "selected_zone_token" not in st.session_state:
    st.session_state.selected_zone_token = None
if "show_token" not in st.session_state:
    st.session_state.show_token = {}


# ==================== Helper Functions ====================

def mask_token(token: str, show: bool = False) -> str:
    """Mask token for security, showing only first/last chars."""
    if show or len(token) <= 16:
        return token
    return f"{token[:8]}...{token[-8:]}"


def refresh_token_list():
    """Refresh the list of zone tokens."""
    try:
        return api_client.list_zone_tokens()
    except Exception as e:
        st.error(f"Failed to load zone tokens: {e}")
        return []


# ==================== Sidebar ====================

with st.sidebar:
    st.header("🔧 Actions")

    # Refresh button
    if st.button("🔄 Refresh", use_container_width=True):
        st.session_state.show_token = {}
        st.rerun()

    st.markdown("---")

    # Zone token selector
    st.subheader("Select Zone")
    zone_tokens = refresh_token_list()

    if zone_tokens:
        zone_ids = [t.get("zone_id") for t in zone_tokens]
        selected = st.selectbox(
            "Zone ID",
            options=[""] + zone_ids,
            key="zone_token_selector",
        )
        if selected:
            st.session_state.selected_zone_token = selected
    else:
        st.info("No zone tokens found. Create one below!")


# ==================== Main Content ====================

# Create tabs
tab1, tab2, tab3 = st.tabs([
    "🆕 Create Zone Token",
    "✏️ Update Zone Token",
    "📊 View All Tokens"
])

# ==================== Tab 1: Create Zone Token ====================

with tab1:
    st.header("Create New Zone Token")

    st.info("💡 **Tip:** Each zone needs a ThingsBoard access token to publish telemetry data.")

    with st.form("create_zone_token_form"):
        col1, col2 = st.columns(2)

        with col1:
            new_zone_id = st.text_input(
                "Zone ID *",
                placeholder="e.g., ZONE_001",
                help="Zone ID (must exist in working_zone table)"
            )

            tb_access_token = st.text_input(
                "ThingsBoard Access Token *",
                placeholder="Paste your ThingsBoard device access token here",
                help="Get this from ThingsBoard device credentials",
                type="password"
            )

        with col2:
            tb_device_id = st.text_input(
                "Device ID (optional)",
                placeholder="e.g., device-123",
                help="Optional ThingsBoard device ID for reference"
            )

            st.markdown("---")
            st.caption("**Note:** Token will be automatically synced to Redis for consumer access.")

        submit = st.form_submit_button("🔑 Create Zone Token", use_container_width=True, type="primary")

        if submit:
            if not new_zone_id or not tb_access_token:
                st.error("⚠️ Zone ID and Access Token are required!")
            else:
                try:
                    result = api_client.create_zone_token(
                        zone_id=new_zone_id,
                        tb_access_token=tb_access_token,
                        tb_device_id=tb_device_id if tb_device_id else None,
                    )
                    st.success(f"✅ Zone token for '{new_zone_id}' created and synced to Redis!")
                    st.session_state.selected_zone_token = new_zone_id
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Failed to create zone token: {e}")


# ==================== Tab 2: Update Zone Token ====================

with tab2:
    st.header("Update Zone Token")

    if not st.session_state.selected_zone_token:
        st.warning("⚠️ Please select a zone from the sidebar first!")
    else:
        zone_id = st.session_state.selected_zone_token

        st.subheader(f"Zone: `{zone_id}`")

        # Display current token
        try:
            token_data = api_client.get_zone_token(zone_id)
            current_token = token_data.get("tb_access_token", "")
            current_device_id = token_data.get("tb_device_id", "")

            # Token visibility toggle
            token_key = f"show_{zone_id}"
            show_current = st.session_state.show_token.get(token_key, False)

            col_token, col_toggle = st.columns([4, 1])
            with col_token:
                st.text_input(
                    "Current Token",
                    value=mask_token(current_token, show_current),
                    disabled=True,
                    key="current_token_display"
                )
            with col_toggle:
                st.write("")  # Spacing
                st.write("")  # Spacing
                if st.button("👁️" if not show_current else "🙈", key="toggle_token"):
                    st.session_state.show_token[token_key] = not show_current
                    st.rerun()

            if current_device_id:
                st.text_input("Current Device ID", value=current_device_id, disabled=True)
            else:
                st.caption("_No device ID set_")

        except Exception as e:
            st.error(f"Failed to load token: {e}")
            current_token = ""
            current_device_id = ""

        st.markdown("---")

        # Update form
        with st.form("update_zone_token_form"):
            st.subheader("Update Token")

            new_token = st.text_input(
                "New ThingsBoard Access Token *",
                placeholder="Enter new token or leave current",
                help="Leave empty to keep current token",
                type="password",
                key="new_token_input"
            )

            new_device_id = st.text_input(
                "Device ID (optional)",
                value=current_device_id,
                placeholder="e.g., device-123",
                key="new_device_id_input"
            )

            col_update, col_delete = st.columns(2)

            with col_update:
                submit_update = st.form_submit_button(
                    "🔄 Update Token",
                    use_container_width=True,
                    type="primary"
                )

            with col_delete:
                submit_delete = st.form_submit_button(
                    "🗑️ Delete Token",
                    use_container_width=True
                )

            if submit_update:
                token_to_use = new_token if new_token else current_token

                if not token_to_use:
                    st.error("⚠️ Access Token cannot be empty!")
                else:
                    try:
                        api_client.update_zone_token(
                            zone_id=zone_id,
                            tb_access_token=token_to_use,
                            tb_device_id=new_device_id if new_device_id else None,
                        )
                        st.success(f"✅ Zone token for '{zone_id}' updated and synced to Redis!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Failed to update zone token: {e}")

            if submit_delete:
                try:
                    api_client.delete_zone_token(zone_id)
                    st.success(f"✅ Zone token for '{zone_id}' deleted!")
                    st.session_state.selected_zone_token = None
                    if token_key in st.session_state.show_token:
                        del st.session_state.show_token[token_key]
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Failed to delete zone token: {e}")


# ==================== Tab 3: View All Tokens ====================

with tab3:
    st.header("All Zone Tokens")

    zone_tokens = refresh_token_list()

    if zone_tokens:
        st.write(f"**Total Zones with Tokens:** {len(zone_tokens)}")

        # Prepare data for display
        display_data = []
        for token_data in zone_tokens:
            zone_id = token_data.get("zone_id", "N/A")
            token = token_data.get("tb_access_token", "")
            device_id = token_data.get("tb_device_id", "N/A")

            # Check if this token should be shown
            token_key = f"show_{zone_id}"
            show = st.session_state.show_token.get(token_key, False)

            display_data.append({
                "Zone ID": zone_id,
                "Access Token": mask_token(token, show),
                "Device ID": device_id if device_id else "-",
                "Status": "✅ Active"
            })

        st.dataframe(
            display_data,
            use_container_width=True,
            hide_index=True,
            height=400
        )

        st.markdown("---")

        # Bulk actions
        st.subheader("⚠️ Danger Zone")
        with st.expander("Bulk Actions", expanded=False):
            st.warning("**Warning:** These actions affect multiple zones!")

            if st.button("👁️ Show All Tokens", help="Reveal all tokens temporarily"):
                for token_data in zone_tokens:
                    zone_id = token_data.get("zone_id")
                    st.session_state.show_token[f"show_{zone_id}"] = True
                st.rerun()

            if st.button("🙈 Hide All Tokens", help="Mask all tokens"):
                st.session_state.show_token = {}
                st.rerun()

    else:
        st.info("📭 No zone tokens found. Create one in the 'Create Zone Token' tab!")
        st.markdown("""
        ### 💡 How to get started:

        1. **Create a zone** in the "Draw Zone Tool" page
        2. **Get ThingsBoard token** from your ThingsBoard device credentials
        3. **Create zone token** in the "Create Zone Token" tab above
        4. **Consumer will use** this token automatically to publish telemetry

        ### 📖 Token Storage:
        - Tokens are stored in database (`zone_access_token` table)
        - Automatically synced to Redis for fast consumer access
        - Consumer reads from `zone:{zone_id}:tb_token` Redis key
        """)


# ==================== Footer ====================

st.markdown("---")
st.caption("Zone ThingsBoard Token Management - Secure token storage with Redis sync")
