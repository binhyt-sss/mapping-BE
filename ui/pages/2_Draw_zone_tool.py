"""
Enhanced Polygon Tool v4.0 for Streamlit
"""
from __future__ import annotations

import streamlit as st
import base64
import io
from typing import List

try:
    from PIL import Image
except ImportError:
    Image = None

from streamlit_drawable_canvas import st_canvas
from utils.config import load_settings
from utils.api_client import api_client

# --- CONFIG ---
ZONE_COLOR = "#00ff0080"  # Green for saved zones (transparent)
DRAW_COLOR = "#ff4b4b"    # Red for drawing/editing

settings = load_settings()

# Dynamic display width based on viewport (will scale with screen size)
DISPLAY_WIDTH = 1200  # Target display width for scaling uploaded images
DEFAULT_CANVAS_WIDTH = 1200  # Fallback canvas width when no image uploaded
DEFAULT_CANVAS_HEIGHT = 800  # Fallback canvas height when no image uploaded

# --- CUSTOM CSS FOR WIDE LAYOUT ---
st.markdown(
    """
<style>
    /* Make container full width */
    .block-container {
        max-width: 100% !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }

    /* Make columns (stHorizontalBlock) wider and use more space */
    [data-testid="stHorizontalBlock"] {
        gap: 2rem !important;
    }

    /* Make column divs use full width */
    [data-testid="column"] {
        width: 100% !important;
        flex: 1 1 auto !important;
    }

    /* Canvas column - make it wider */
    [data-testid="column"]:nth-child(2) {
        min-width: 65% !important;
    }

    /* Canvas responsive */
    canvas {
        max-width: 100% !important;
        height: auto !important;
        border-radius: 8px !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1) !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

# --- SESSION STATE INITIALIZATION ---
def init_state():
    """Initialize session state variables"""
    if "canvas_key" not in st.session_state:
        st.session_state.canvas_key = 0
    if "current_real_points" not in st.session_state:
        st.session_state.current_real_points = []
    if "loaded_zones" not in st.session_state:
        st.session_state.loaded_zones = []
    if "selected_zone_id" not in st.session_state:
        st.session_state.selected_zone_id = None
    if "drawing_mode" not in st.session_state:
        st.session_state.drawing_mode = "rect"
    if "show_all_zones" not in st.session_state:
        st.session_state.show_all_zones = False
    if "zones_loaded" not in st.session_state:
        st.session_state.zones_loaded = False
    if "selected_camera_id" not in st.session_state:
        st.session_state.selected_camera_id = None
    if "current_alert_config" not in st.session_state:
        st.session_state.current_alert_config = {
            "threshold_people": 2,
            "threshold_seconds": 30,
            "noise_filter_sec": 10,
            "enabled": True
        }
    if "minio_image" not in st.session_state:
        st.session_state.minio_image = None
    if "cameras_list" not in st.session_state:
        st.session_state.cameras_list = []


# --- UTILITY FUNCTIONS ---
def calculate_scale(pil_image):
    """Calculate display scaling"""
    real_w, real_h = pil_image.size
    scale = real_w / DISPLAY_WIDTH
    display_w = DISPLAY_WIDTH
    display_h = int(real_h / scale)
    return scale, display_w, display_h, real_w, real_h


def pil_to_base64(pil_image):
    """Convert PIL Image to base64 data URL for canvas background"""
    buffered = io.BytesIO()
    pil_image.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return f"data:image/png;base64,{img_str}"


def load_cameras():
    """Load cameras from API"""
    try:
        cameras = api_client.list_cameras()
        st.session_state.cameras_list = cameras
        return cameras
    except Exception as e:
        st.error(f"Failed to load cameras: {e}")
        return []


def load_camera_image_from_minio(camera_id: int, image_name: str = "1.jpg"):
    """Load camera image from MinIO"""
    try:
        image_data = api_client.get_camera_picture(camera_id, image_name)
        if Image and image_data:
            return Image.open(io.BytesIO(image_data))
        return None
    except Exception as e:
        return None


def load_zones_from_db(camera_id: int | None = None):
    """Load zones from database"""
    try:
        db_zones = api_client.list_zones(camera_id=camera_id)
        st.session_state.loaded_zones = db_zones
        st.toast(f"Loaded {len(db_zones)} zones from database", icon="✅")
        return True
    except Exception as e:
        st.session_state.loaded_zones = []
        st.error(f"Failed to load zones: {e}")
        return False


def load_zone_types() -> List[str]:
    """Load zone types from API with fallback defaults."""
    try:
        zone_types = api_client.list_zone_types()
    except Exception as exc:
        st.warning(f"Failed to load zone types: {exc}")
        zone_types = []

    defaults = ["ocr", "tracking", "counting_item"]
    if not zone_types:
        return defaults

    ordered = []
    for item in zone_types + defaults:
        if item and item not in ordered:
            ordered.append(item)
    return ordered


def extract_rect_points(canvas_result, scale):
    """Extract rectangle from canvas and convert to 4-point real coordinates"""
    if canvas_result.json_data is None:
        return []

    objects = canvas_result.json_data.get("objects", [])
    if not objects:
        return []

    # Get the last drawn rectangle
    for obj in reversed(objects):
        if obj.get("type") == "rect":
            # FabricJS rect: {left, top, width, height, scaleX, scaleY}
            left = obj.get("left", 0)
            top = obj.get("top", 0)
            width = obj.get("width", 0) * obj.get("scaleX", 1)
            height = obj.get("height", 0) * obj.get("scaleY", 1)

            # Calculate 4 corners (clockwise from top-left)
            x1, y1 = left, top
            x2, y2 = left + width, top
            x3, y3 = left + width, top + height
            x4, y4 = left, top + height

            # Convert to real coordinates
            points = [
                [int(x1 * scale), int(y1 * scale)],
                [int(x2 * scale), int(y2 * scale)],
                [int(x3 * scale), int(y3 * scale)],
                [int(x4 * scale), int(y4 * scale)]
            ]

            return points

    return []


def points_to_payload(points: List[List[int]]) -> dict:
    """Convert points list to API payload format"""
    pts = (points + [[0, 0]] * 4)[:4]
    return {
        "x1": int(pts[0][0]),
        "y1": int(pts[0][1]),
        "x2": int(pts[1][0]),
        "y2": int(pts[1][1]),
        "x3": int(pts[2][0]),
        "y3": int(pts[2][1]),
        "x4": int(pts[3][0]),
        "y4": int(pts[3][1]),
    }


def generate_unique_zone_id() -> str:
    """Generate unique zone_id like ZONE_001, ZONE_002... by checking database"""
    # Get ALL zones from database (not filtered by camera_id) to ensure global uniqueness
    try:
        db_zones = api_client.list_zones(camera_id=None)
        existing_zone_ids = [z.get('zone_id', '') for z in db_zones]
    except Exception:
        # Fallback to session state if database query fails
        existing_zone_ids = [z.get('zone_id', '') for z in st.session_state.loaded_zones]

    zone_numbers = []

    for zid in existing_zone_ids:
        if isinstance(zid, str) and zid.startswith("ZONE_"):
            try:
                num = int(zid.replace("ZONE_", ""))
                zone_numbers.append(num)
            except ValueError:
                pass
        elif isinstance(zid, int):
            zone_numbers.append(zid)

    next_zone_num = max(zone_numbers) + 1 if zone_numbers else 1
    return f"ZONE_{next_zone_num:03d}"


# --- MAIN APPLICATION ---
def main():
    init_state()
    zone_type_options = load_zone_types()

    # Load cameras if not loaded
    if not st.session_state.cameras_list:
        load_cameras()

    st.markdown("# Enhanced Polygon Tool v4.0")

    # --- IMAGE SOURCE SELECTION ---
    with st.expander("Background Image", expanded=True):
        image_source = st.radio(
            "Image Source",
            options=["From MinIO (Camera)", "Upload File"],
            horizontal=True,
            help="Choose to load image from MinIO or upload manually"
        )

        bg_image = None

        if image_source == "From MinIO (Camera)":
            col_cam, col_img, col_load = st.columns([2, 2, 1])

            with col_cam:
                if st.session_state.cameras_list:
                    selected_cam = st.selectbox(
                        "Select Camera",
                        options=st.session_state.cameras_list,
                        format_func=lambda x: f"{x.get('camera_name', 'Unnamed')} (ID: {x.get('camera_id')})",
                        key="minio_camera_select"
                    )
                    minio_camera_id = selected_cam.get('camera_id') if selected_cam else None
                else:
                    st.warning("No cameras available")
                    minio_camera_id = None

            with col_img:
                image_name = st.text_input(
                    "Image Name",
                    value="1.jpg",
                    help="Image filename in MinIO (e.g., 1.jpg)",
                    key="minio_image_name"
                )

            with col_load:
                st.write("")  # Spacing
                st.write("")  # Spacing
                if st.button("Load Image", type="primary", key="load_minio_btn"):
                    if minio_camera_id:
                        with st.spinner("Loading image from MinIO..."):
                            loaded_img = load_camera_image_from_minio(minio_camera_id, image_name)
                            if loaded_img:
                                st.session_state.minio_image = loaded_img
                                st.success(f"Loaded image for camera {minio_camera_id}")
                                st.rerun()
                            else:
                                st.error(f"Failed to load image '{image_name}' for camera {minio_camera_id}")
                    else:
                        st.error("Please select a camera first")

            # Use stored MinIO image
            if st.session_state.minio_image:
                bg_image = st.session_state.minio_image

        else:
            # Upload file option
            uploaded_file = st.file_uploader(
                "Upload camera frame to draw zones on",
                type=['png', 'jpg', 'jpeg'],
                help="Upload a camera frame image",
                key="upload_shared"
            )
            if uploaded_file and Image:
                bg_image = Image.open(uploaded_file)
                # Clear MinIO image when uploading new file
                st.session_state.minio_image = None

    # Calculate image scaling (shared)
    scale_factor = 1.0
    disp_w = DEFAULT_CANVAS_WIDTH
    disp_h = DEFAULT_CANVAS_HEIGHT

    if bg_image and Image:
        scale_factor, disp_w, disp_h, real_w, real_h = calculate_scale(bg_image)

        st.info(
            f"Original: {real_w} x {real_h} px | "
            f"Display: {disp_w} x {disp_h} px | "
            f"Scale: {scale_factor:.2f}x"
        )

    # Adjust column ratio for better layout (25% control, 75% canvas)
    col_control, col_canvas = st.columns([2, 6])

    with col_control:
        # Create tabs for Create and Update workflows
        tab_create, tab_update = st.tabs(["Create New Zone", "Edit Existing Zone"])

        # ========== TAB 1: CREATE NEW ZONE ==========
        with tab_create:
            st.subheader("1. Camera Settings")
            cameras = st.session_state.cameras_list or api_client.list_cameras()
            if cameras:
                camera_id = st.selectbox(
                    label="Select Camera ID*",
                    options=cameras,
                    index=0,
                    format_func=lambda x: f"{x.get('camera_name')} (ID: {x.get('camera_id')})",
                    key="camera_create_select"
                ).get('camera_id')
            else:
                st.warning("No cameras available")
                camera_id = None

            st.markdown("---")
            st.subheader("2. Zone Type")
            zone_type_create = st.selectbox(
                label="Zone Type*",
                options=zone_type_options,
                index=zone_type_options.index("ocr") if "ocr" in zone_type_options else 0,
                help="Select zone type for this zone",
                key="zone_type_create"
            )

            st.markdown("---")
            st.subheader("3. Draw Rectangle")

            if st.button(
                "Start Drawing",
                use_container_width=True,
                type="primary"
            ):
                st.session_state.drawing_mode = "rect"
                st.session_state.current_real_points = []
                st.session_state.selected_zone_id = None
                st.session_state.canvas_key += 1
                st.rerun()

            st.info("**Draw Mode:** Drag on canvas to create rectangle")

            # --- COORDINATE EDITOR ---
            st.markdown("---")
            st.subheader("4. Coordinates")

            # Point counter
            num_points = len([p for p in st.session_state.current_real_points if p[0] != 0 or p[1] != 0])
            st.markdown(f"**Points:** {num_points}/4")

            # Data editor for manual coordinate input
            if st.session_state.current_real_points:
                points_to_show = st.session_state.current_real_points[:4]
            else:
                points_to_show = [[0, 0], [0, 0], [0, 0], [0, 0]]

            # Ensure we have exactly 4 points
            while len(points_to_show) < 4:
                points_to_show.append([0, 0])

            editor_data = [
                {"Point": f"P{i+1}", "X": int(p[0]), "Y": int(p[1])}
                for i, p in enumerate(points_to_show[:4])
            ]

            edited_df = st.data_editor(
                editor_data,
                hide_index=True,
                use_container_width=True,
                key=f"editor_create_{st.session_state.canvas_key}"
            )

            # Update canvas from table
            if st.button("Update Canvas", use_container_width=True, key="update_canvas_create"):
                new_points = [[r['X'], r['Y']] for r in edited_df]
                st.session_state.current_real_points = new_points
                st.session_state.canvas_key += 1
                st.success("Updated canvas")
                st.rerun()

            # --- ZONE DETAILS ---
            st.markdown("---")
            st.subheader("5. Zone Details")

            zone_name_create = st.text_input("Zone Name", "New_Zone_01", key="zone_name_create")

            # --- CREATE ACTION ---
            st.markdown("---")
            st.subheader("6. Create Zone")

            if st.button("Create New Zone", type="primary", use_container_width=True, key="create_btn"):
                pts = st.session_state.current_real_points
                valid_points = [p for p in pts if p[0] != 0 or p[1] != 0]

                if len(valid_points) < 4:
                    st.error(f"Need 4 points! (Current: {len(valid_points)})")
                elif not camera_id:
                    st.error("Please select a camera first")
                else:
                    final_pts = valid_points[:4]
                    new_zone_id = generate_unique_zone_id()

                    payload = {
                        "zone_id": new_zone_id,
                        "zone_name": zone_name_create,
                        "zone_type": zone_type_create,
                        "camera_id": int(camera_id),
                        **points_to_payload(final_pts)
                    }

                    try:
                        created = api_client.create_zone(payload)
                        created_id = created.get("zone_id", new_zone_id)

                        st.success(f"Zone '{zone_name_create}' created (ID: {created_id})")
                        st.session_state.current_real_points = []
                        st.session_state.canvas_key += 1
                        load_zones_from_db(camera_id=int(camera_id))
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Create failed: {exc}")

            # Clear button
            if st.button("Clear All", use_container_width=True, key="clear_create"):
                st.session_state.current_real_points = []
                st.session_state.canvas_key += 1
                st.rerun()

        # ========== TAB 2: EDIT EXISTING ZONE ==========
        with tab_update:
            st.subheader("1. Load Zones")

            # Camera ID for filtering
            cam_col2, reload_col2 = st.columns([3, 1])
            with cam_col2:
                cameras_edit = st.session_state.cameras_list or api_client.list_cameras()
                if cameras_edit:
                    camera_id_edit = st.selectbox(
                        label="Select Camera ID*",
                        options=cameras_edit,
                        index=0,
                        format_func=lambda x: f"{x.get('camera_name')} (ID: {x.get('camera_id')})",
                        key="camera_id_edit_selector"
                    ).get('camera_id')
                else:
                    st.warning("No cameras available")
                    camera_id_edit = None

            with reload_col2:
                if st.button("Reload", help="Reload zones", key="reload_edit"):
                    if camera_id_edit:
                        st.session_state.selected_camera_id = int(camera_id_edit)
                        if load_zones_from_db(camera_id=int(camera_id_edit)):
                            st.session_state.canvas_key += 1
                            st.rerun()

            # Toggle background zones
            show_bg = st.checkbox(
                "Show all zones as background",
                value=st.session_state.show_all_zones,
                help="Display all zones as green overlays",
                key="show_bg_edit"
            )
            if show_bg != st.session_state.show_all_zones:
                st.session_state.show_all_zones = show_bg
                st.session_state.canvas_key += 1
                st.rerun()

            # Zone selector
            st.markdown("---")
            st.subheader("2. Select Zone")

            if st.session_state.loaded_zones:
                zone_options = {
                    f"{z.get('zone_name', 'Unnamed')} (ID: {z.get('zone_id')})": z.get('zone_id')
                    for z in st.session_state.loaded_zones
                }

                selected_display = st.selectbox(
                    "Choose zone to edit:",
                    options=["-- Select Zone --"] + list(zone_options.keys()),
                    key="zone_selector_edit"
                )

                if selected_display != "-- Select Zone --":
                    selected_id = zone_options[selected_display]

                    if st.button("Load Zone for Editing", use_container_width=True, key="load_zone_edit"):
                        zone = next(
                            (z for z in st.session_state.loaded_zones if z.get('zone_id') == selected_id),
                            None
                        )
                        if zone:
                            st.session_state.selected_zone_id = selected_id
                            st.session_state.current_real_points = [
                                [int(zone.get('x1', 0)), int(zone.get('y1', 0))],
                                [int(zone.get('x2', 0)), int(zone.get('y2', 0))],
                                [int(zone.get('x3', 0)), int(zone.get('y3', 0))],
                                [int(zone.get('x4', 0)), int(zone.get('y4', 0))]
                            ]
                            st.session_state.drawing_mode = "transform"

                            # Load alert config if exists
                            try:
                                alert_cfg = api_client.get_alert_config(selected_id)
                                if alert_cfg:
                                    st.session_state.current_alert_config = {
                                        "threshold_people": alert_cfg.get("threshold_people", 2),
                                        "threshold_seconds": alert_cfg.get("threshold_seconds", 30),
                                        "noise_filter_sec": alert_cfg.get("noise_filter_sec", 10),
                                        "enabled": alert_cfg.get("enabled", True)
                                    }
                            except Exception:
                                pass

                            st.session_state.canvas_key += 1
                            st.success(f"Loaded {zone.get('zone_name', 'zone')}")
                            st.rerun()

                # Show zones table
                st.markdown("---")
                st.caption("**All Zones:**")
                st.dataframe(
                    st.session_state.loaded_zones,
                    use_container_width=True,
                    hide_index=True,
                    height=200
                )
            else:
                st.info("No zones loaded. Click reload button")

            # --- ZONE TYPE ---
            st.markdown("---")
            st.subheader("3. Zone Type")

            # Pre-fill zone type if editing
            default_type_edit = "ocr"
            if st.session_state.selected_zone_id:
                current_zone_for_type = next(
                    (z for z in st.session_state.loaded_zones
                     if z.get('zone_id') == st.session_state.selected_zone_id),
                    None
                )
                if current_zone_for_type:
                    default_type_edit = current_zone_for_type.get('zone_type', 'ocr')

            zone_type_options_edit = list(zone_type_options)
            if default_type_edit and default_type_edit not in zone_type_options_edit:
                zone_type_options_edit.insert(0, default_type_edit)
            edit_index = zone_type_options_edit.index(default_type_edit) if default_type_edit in zone_type_options_edit else 0

            zone_type_edit = st.selectbox(
                label="Zone Type*",
                options=zone_type_options_edit,
                index=edit_index,
                help="Select zone type for this zone",
                key="zone_type_edit"
            )

            # --- EDIT MODE ---
            st.markdown("---")
            st.subheader("4. Edit Mode")

            if st.button(
                "Enable Transform Mode",
                use_container_width=True,
                type="primary" if st.session_state.drawing_mode == "transform" else "secondary",
                key="transform_btn"
            ):
                st.session_state.drawing_mode = "transform"
                st.session_state.canvas_key += 1
                st.rerun()

            st.info("**Edit Mode:** Select zone on canvas and drag to resize")

            # --- COORDINATE EDITOR ---
            st.markdown("---")
            st.subheader("5. Coordinates")

            # Point counter
            num_points_edit = len([p for p in st.session_state.current_real_points if p[0] != 0 or p[1] != 0])
            st.markdown(f"**Points:** {num_points_edit}/4")

            # Data editor
            if st.session_state.current_real_points:
                points_to_show_edit = st.session_state.current_real_points[:4]
            else:
                points_to_show_edit = [[0, 0], [0, 0], [0, 0], [0, 0]]

            while len(points_to_show_edit) < 4:
                points_to_show_edit.append([0, 0])

            editor_data_edit = [
                {"Point": f"P{i+1}", "X": int(p[0]), "Y": int(p[1])}
                for i, p in enumerate(points_to_show_edit[:4])
            ]

            edited_df_edit = st.data_editor(
                editor_data_edit,
                hide_index=True,
                use_container_width=True,
                key=f"editor_edit_{st.session_state.canvas_key}"
            )

            if st.button("Update Canvas", use_container_width=True, key="update_canvas_edit"):
                new_points = [[r['X'], r['Y']] for r in edited_df_edit]
                st.session_state.current_real_points = new_points
                st.session_state.canvas_key += 1
                st.success("Updated canvas")
                st.rerun()

            # --- ZONE DETAILS ---
            st.markdown("---")
            st.subheader("6. Zone Details")

            # Pre-fill zone name if editing
            default_name_edit = "Zone"
            if st.session_state.selected_zone_id:
                current_zone = next(
                    (z for z in st.session_state.loaded_zones
                     if z.get('zone_id') == st.session_state.selected_zone_id),
                    None
                )
                if current_zone:
                    default_name_edit = current_zone.get('zone_name', 'Zone')

            zone_name_edit = st.text_input("Zone Name", default_name_edit, key="zone_name_edit")

            # --- UPDATE/DELETE ACTIONS ---
            st.markdown("---")
            st.subheader("7. Actions")

            col_update, col_delete = st.columns(2)

            with col_update:
                if st.button("Update Zone", type="primary", use_container_width=True, key="update_btn"):
                    target_id = st.session_state.selected_zone_id

                    if not target_id:
                        st.error("Select a zone first")
                    elif not camera_id_edit:
                        st.error("Please select a camera first")
                    else:
                        pts = st.session_state.current_real_points
                        valid_points = [p for p in pts if p[0] != 0 or p[1] != 0]

                        if len(valid_points) < 4:
                            st.error(f"Need 4 points! (Current: {len(valid_points)})")
                        else:
                            final_pts = valid_points[:4]

                            payload = {
                                "zone_id": target_id,
                                "zone_name": zone_name_edit,
                                "zone_type": zone_type_edit,
                                "camera_id": int(camera_id_edit),
                                **points_to_payload(final_pts)
                            }

                            try:
                                api_client.update_zone(target_id, payload)

                                st.success(f"Zone '{zone_name_edit}' updated")
                                st.session_state.current_real_points = []
                                st.session_state.selected_zone_id = None
                                st.session_state.canvas_key += 1
                                load_zones_from_db(camera_id=int(camera_id_edit))
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Update failed: {exc}")

            with col_delete:
                if st.button("Delete Zone", use_container_width=True, key="delete_btn"):
                    target_id = st.session_state.selected_zone_id

                    if not target_id:
                        st.error("Select a zone first")
                    else:
                        try:
                            api_client.delete_zone(target_id)
                            st.success("Zone deleted")
                            st.session_state.current_real_points = []
                            st.session_state.selected_zone_id = None
                            st.session_state.canvas_key += 1
                            if camera_id_edit:
                                load_zones_from_db(camera_id=int(camera_id_edit))
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Delete failed: {exc}")

            # Clear button
            if st.button("Clear Selection", use_container_width=True, key="clear_edit"):
                st.session_state.current_real_points = []
                st.session_state.selected_zone_id = None
                st.session_state.canvas_key += 1
                st.rerun()

    # --- RIGHT COLUMN: CANVAS (STICKY) ---
    with col_canvas:
        # Always show canvas (even without background image)
        mode_label = "Rectangle Drawing" if st.session_state.drawing_mode == "rect" else "Zone Editing"
        st.write(f"#### {mode_label} Canvas")

        if st.session_state.drawing_mode == "rect":
            st.caption("**Draw Mode:** Drag to create rectangle")
        else:
            st.caption("**Edit Mode:** Select zone and drag corners/edges to resize")

        # Prepare initial drawing
        initial_drawing = {"version": "4.4.0", "objects": []}

        # Add loaded zones as background (only if checkbox enabled)
        if st.session_state.show_all_zones and st.session_state.loaded_zones:
            for z in st.session_state.loaded_zones:
                # Skip currently editing zone
                if z.get('zone_id') == st.session_state.selected_zone_id:
                    continue

                # Scale to display coordinates
                x1 = z.get('x1', 0) / scale_factor
                y1 = z.get('y1', 0) / scale_factor
                x2 = z.get('x2', 0) / scale_factor
                y2 = z.get('y2', 0) / scale_factor
                x3 = z.get('x3', 0) / scale_factor
                y3 = z.get('y3', 0) / scale_factor
                x4 = z.get('x4', 0) / scale_factor
                y4 = z.get('y4', 0) / scale_factor

                # Calculate rect bounds
                left = min(x1, x2, x3, x4)
                top = min(y1, y2, y3, y4)
                width = max(x1, x2, x3, x4) - left
                height = max(y1, y2, y3, y4) - top

                initial_drawing["objects"].append({
                    "type": "rect",
                    "version": "4.4.0",
                    "left": left,
                    "top": top,
                    "width": width,
                    "height": height,
                    "fill": "rgba(0, 255, 0, 0.15)",
                    "stroke": "#00cc00",
                    "strokeWidth": 2,
                    "selectable": False,
                    "evented": False
                })

        # Add current editing zone (red, editable rectangle)
        if st.session_state.current_real_points and len(st.session_state.current_real_points) >= 4:
            pts = st.session_state.current_real_points[:4]
            valid = [p for p in pts if p[0] != 0 or p[1] != 0]

            if len(valid) >= 4:
                # Convert to display coords
                x1 = pts[0][0] / scale_factor
                y1 = pts[0][1] / scale_factor
                x2 = pts[1][0] / scale_factor
                y2 = pts[1][1] / scale_factor
                x3 = pts[2][0] / scale_factor
                y3 = pts[2][1] / scale_factor
                x4 = pts[3][0] / scale_factor
                y4 = pts[3][1] / scale_factor

                # Calculate rect bounds
                left = min(x1, x2, x3, x4)
                top = min(y1, y2, y3, y4)
                width = max(x1, x2, x3, x4) - left
                height = max(y1, y2, y3, y4) - top

                initial_drawing["objects"].append({
                    "type": "rect",
                    "version": "4.4.0",
                    "left": left,
                    "top": top,
                    "width": width,
                    "height": height,
                    "fill": "rgba(255, 75, 75, 0.3)",
                    "stroke": DRAW_COLOR,
                    "strokeWidth": 3,
                    "selectable": st.session_state.drawing_mode == "transform"
                })

        # Canvas component
        canvas_result = st_canvas(
            fill_color="rgba(255, 75, 75, 0.3)",
            stroke_width=3,
            stroke_color=DRAW_COLOR,
            background_image=bg_image if bg_image else None,
            background_color="#f6f6f6" if not bg_image else None,
            update_streamlit=True,
            height=disp_h,
            width=disp_w,
            drawing_mode=st.session_state.drawing_mode,
            point_display_radius=5,
            initial_drawing=initial_drawing,
            key=f"canvas_{st.session_state.canvas_key}",
            display_toolbar=True,
        )

        # Auto-sync: Extract rectangle points from canvas
        if canvas_result.json_data is not None:
            new_points = extract_rect_points(canvas_result, scale_factor)

            # Only update if points changed (avoid infinite loop)
            if new_points and new_points != st.session_state.current_real_points:
                st.session_state.current_real_points = new_points
                st.rerun()

        if not bg_image:
            st.info("**Load an image from MinIO or upload a file to enable background**")

        st.markdown("""
        ### How to use:
        1. **Load Image**: Select camera and load from MinIO, or upload manually
        2. **Set Camera ID** for the zone
        3. **Draw Mode**: Click "Start Drawing" and drag to create rectangle
        4. **Edit Mode**: Load existing zone and drag to resize
        5. **Manual Edit**: Adjust coordinates in the table
        6. **Save**: Click Create/Update to save to database

        ### Features:
        - Real-time sync between canvas and table
        - Automatic scaling preserves original coordinates
        - Camera filtering for multi-camera setups
        - Background overlay to visualize all zones
        - Load images directly from MinIO storage
        """)


if __name__ == "__main__":
    main()
