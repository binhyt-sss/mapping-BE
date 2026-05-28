"""
Camera Management Page
Manage cameras: Create, Read, Update, Delete
"""
from __future__ import annotations

import streamlit as st
from typing import Dict
from io import BytesIO

try:
    from PIL import Image
except ImportError:
    Image = None

from utils.api_client import api_client

# --- CUSTOM CSS ---
st.markdown(
    """
<style>
    .block-container {
        max-width: 100% !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

# --- SESSION STATE INITIALIZATION ---
def init_state():
    """Initialize session state variables"""
    if "cameras" not in st.session_state:
        st.session_state.cameras = []
    if "selected_camera_id" not in st.session_state:
        st.session_state.selected_camera_id = None


# --- UTILITY FUNCTIONS ---
def load_cameras():
    """Load all cameras from database"""
    try:
        cameras = api_client.list_cameras()
        st.session_state.cameras = cameras
        st.toast(f"Loaded {len(cameras)} cameras", icon="✅")
        return True
    except Exception as e:
        st.session_state.cameras = []
        st.error(f"Failed to load cameras: {e}")
        return False


def load_camera_picture(camera_id: int, image_name: str = "1.jpg"):
    """Load camera picture from MinIO"""
    try:
        image_data = api_client.get_camera_picture(camera_id, image_name)
        if Image and image_data:
            return Image.open(BytesIO(image_data))
        return None
    except Exception:
        return None


# --- MAIN APPLICATION ---
def main():
    init_state()

    st.markdown("# Camera Management")

    # Load cameras on first run
    if not st.session_state.cameras:
        load_cameras()

    # Create tabs for different operations
    tab_list, tab_create, tab_edit = st.tabs([
        "Camera List",
        "Create Camera",
        "Edit Camera"
    ])

    # ========== TAB 1: CAMERA LIST ==========
    with tab_list:
        st.subheader("All Cameras")

        col1, col2 = st.columns([3, 1])
        with col1:
            st.caption(f"Total cameras: {len(st.session_state.cameras)}")
        with col2:
            if st.button("Reload", use_container_width=True, key="reload_list"):
                load_cameras()
                st.rerun()

        if st.session_state.cameras:
            # Display cameras in a grid with pictures
            for i in range(0, len(st.session_state.cameras), 3):
                cols = st.columns(3)
                for j, col in enumerate(cols):
                    if i + j < len(st.session_state.cameras):
                        camera = st.session_state.cameras[i + j]
                        with col:
                            with st.container(border=True):
                                st.markdown(f"**{camera.get('camera_name', 'Unnamed')}**")
                                st.caption(f"ID: {camera.get('camera_id')}")

                                # Try to load camera picture
                                img = load_camera_picture(camera.get('camera_id'))
                                if img:
                                    st.image(img, use_column_width=True)
                                else:
                                    st.info("No picture available")

                                st.text(f"Resolution: {camera.get('frame_width', 0)}x{camera.get('frame_height', 0)}")
                                if camera.get('camera_url'):
                                    st.text(f"URL: {camera.get('camera_url')[:30]}...")

            # Also show as table
            with st.expander("View as Table"):
                st.dataframe(
                    st.session_state.cameras,
                    use_container_width=True,
                    hide_index=True,
                    height=400
                )
        else:
            st.info("No cameras found. Create a new camera using the 'Create Camera' tab.")

    # ========== TAB 2: CREATE CAMERA ==========
    with tab_create:
        st.subheader("Create New Camera")

        with st.form("create_camera_form"):
            camera_name = st.text_input(
                "Camera Name*",
                placeholder="e.g., Front Door Camera",
                help="Enter a descriptive name for the camera"
            )

            camera_url = st.text_input(
                "Camera URL*",
                placeholder="rtsp://username:password@ip:port/stream",
                help="Enter the RTSP stream URL"
            )

            col1, col2 = st.columns(2)
            with col1:
                frame_width = st.number_input(
                    "Frame Width*",
                    min_value=1,
                    max_value=7680,
                    value=1920,
                    help="Frame width in pixels"
                )
            with col2:
                frame_height = st.number_input(
                    "Frame Height*",
                    min_value=1,
                    max_value=4320,
                    value=1080,
                    help="Frame height in pixels"
                )

            submit_create = st.form_submit_button(
                "Create Camera",
                type="primary",
                use_container_width=True
            )

            if submit_create:
                if not camera_name:
                    st.error("Camera name is required!")
                elif not camera_url:
                    st.error("Camera URL is required!")
                else:
                    payload = {
                        "camera_name": camera_name,
                        "camera_url": camera_url,
                        "frame_width": int(frame_width),
                        "frame_height": int(frame_height),
                    }

                    try:
                        created = api_client.create_camera(payload)
                        st.success(f"Camera '{camera_name}' created successfully!")
                        load_cameras()
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Failed to create camera: {exc}")

    # ========== TAB 3: EDIT CAMERA ==========
    with tab_edit:
        st.subheader("Edit Camera")

        # Camera selector
        col1, col2 = st.columns([3, 1])
        with col1:
            if st.session_state.cameras:
                camera_options = {
                    f"{c.get('camera_name', 'Unnamed')} (ID: {c.get('camera_id')})": c.get('camera_id')
                    for c in st.session_state.cameras
                }

                selected_display = st.selectbox(
                    "Select camera to edit:",
                    options=["-- Select Camera --"] + list(camera_options.keys()),
                    key="camera_selector_edit"
                )

                if selected_display != "-- Select Camera --":
                    st.session_state.selected_camera_id = camera_options[selected_display]
            else:
                st.info("No cameras available. Load cameras first.")
                st.session_state.selected_camera_id = None

        with col2:
            if st.button("Reload", use_container_width=True, key="reload_edit"):
                load_cameras()
                st.rerun()

        # Edit form
        if st.session_state.selected_camera_id:
            current_camera = next(
                (c for c in st.session_state.cameras
                 if c.get('camera_id') == st.session_state.selected_camera_id),
                None
            )

            if current_camera:
                st.markdown("---")

                # Show current camera picture
                col_img, col_info = st.columns([1, 2])
                with col_img:
                    img = load_camera_picture(current_camera.get('camera_id'))
                    if img:
                        st.image(img, caption="Current Picture", use_column_width=True)
                    else:
                        st.info("No picture available")

                with col_info:
                    st.caption(f"**Editing Camera ID:** {current_camera.get('camera_id')}")

                    with st.form("edit_camera_form"):
                        camera_name_edit = st.text_input(
                            "Camera Name*",
                            value=current_camera.get('camera_name', ''),
                            help="Enter a descriptive name for the camera"
                        )

                        camera_url_edit = st.text_input(
                            "Camera URL*",
                            value=current_camera.get('camera_url', ''),
                            help="Enter the RTSP stream URL"
                        )

                        col1, col2 = st.columns(2)
                        with col1:
                            frame_width_edit = st.number_input(
                                "Frame Width*",
                                min_value=1,
                                max_value=7680,
                                value=current_camera.get('frame_width', 1920),
                                help="Frame width in pixels"
                            )
                        with col2:
                            frame_height_edit = st.number_input(
                                "Frame Height*",
                                min_value=1,
                                max_value=4320,
                                value=current_camera.get('frame_height', 1080),
                                help="Frame height in pixels"
                            )

                        col_update, col_delete = st.columns(2)

                        with col_update:
                            submit_update = st.form_submit_button(
                                "Update Camera",
                                type="primary",
                                use_container_width=True
                            )

                        with col_delete:
                            submit_delete = st.form_submit_button(
                                "Delete Camera",
                                use_container_width=True
                            )

                        if submit_update:
                            if not camera_name_edit:
                                st.error("Camera name is required!")
                            elif not camera_url_edit:
                                st.error("Camera URL is required!")
                            else:
                                payload = {
                                    "camera_id": st.session_state.selected_camera_id,
                                    "camera_name": camera_name_edit,
                                    "camera_url": camera_url_edit,
                                    "frame_width": int(frame_width_edit),
                                    "frame_height": int(frame_height_edit),
                                }

                                try:
                                    api_client.update_camera(st.session_state.selected_camera_id, payload)
                                    st.success(f"Camera '{camera_name_edit}' updated successfully!")
                                    st.session_state.selected_camera_id = None
                                    load_cameras()
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Failed to update camera: {exc}")

                        if submit_delete:
                            try:
                                api_client.delete_camera(st.session_state.selected_camera_id)
                                st.success("Camera deleted successfully!")
                                st.session_state.selected_camera_id = None
                                load_cameras()
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Failed to delete camera: {exc}")


if __name__ == "__main__":
    main()
