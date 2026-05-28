"""Camera alert configuration for tracking zones."""
from __future__ import annotations

from typing import Dict, List, Optional

import streamlit as st

from utils.api_client import api_client


st.set_page_config(
    page_title="Camera Config",
    page_icon="C",
    layout="wide",
)

st.title("Camera Config")
st.markdown("---")


def load_cameras() -> List[Dict]:
    try:
        return api_client.list_cameras()
    except Exception as exc:
        st.error(f"Failed to load cameras: {exc}")
        return []


def load_tracking_zones(camera_id: Optional[int]) -> List[Dict]:
    try:
        zones = api_client.list_zones(camera_id=camera_id)
    except Exception as exc:
        st.error(f"Failed to load zones: {exc}")
        return []
    return [
        zone for zone in zones
        if zone.get("zone_type") in ("tracking", "person_tracking")
    ]


def load_alert_config(zone_id: str) -> Optional[Dict]:
    try:
        return api_client.get_alert_config(zone_id)
    except Exception:
        return None


def init_state() -> None:
    if "alert_cfg_form" not in st.session_state:
        st.session_state.alert_cfg_form = {
            "threshold_people": 2,
            "threshold_seconds": 30,
            "noise_filter_sec": 10,
            "enabled": True,
        }
    if "selected_zone_id" not in st.session_state:
        st.session_state.selected_zone_id = None


init_state()

with st.sidebar:
    st.header("Filters")
    cameras = load_cameras()
    camera_options = {"All": None}
    for camera in cameras:
        camera_id = camera.get("camera_id")
        if camera_id is not None:
            display = f"{camera_id} - {camera.get('camera_name', '')}"
            camera_options[display] = int(camera_id)

    camera_label = st.selectbox("Camera", options=list(camera_options.keys()))
    selected_camera_id = camera_options.get(camera_label)


left_col, right_col = st.columns([2, 3])

with left_col:
    st.subheader("Tracking zones")
    zones = load_tracking_zones(selected_camera_id)
    if not zones:
        st.info("No tracking zones found for this camera.")
    else:
        st.dataframe(zones, use_container_width=True, hide_index=True, height=300)

    st.markdown("---")
    zone_options = {}
    for zone in zones:
        zone_id = zone.get("zone_id")
        if not zone_id:
            continue
        label = f"{zone_id} | {zone.get('zone_name', '')}"
        zone_options[label] = zone_id

    selected_label = st.selectbox(
        "Select zone",
        options=["-- Select Zone --"] + list(zone_options.keys()),
    )
    if selected_label != "-- Select Zone --":
        st.session_state.selected_zone_id = zone_options[selected_label]

    if st.button("Load config", use_container_width=True):
        zone_id = st.session_state.selected_zone_id
        if not zone_id:
            st.error("Please select a zone.")
        else:
            cfg = load_alert_config(zone_id)
            if cfg:
                st.session_state.alert_cfg_form = {
                    "threshold_people": cfg.get("threshold_people", 2),
                    "threshold_seconds": cfg.get("threshold_seconds", 30),
                    "noise_filter_sec": cfg.get("noise_filter_sec", 10),
                    "enabled": cfg.get("enabled", True),
                }
                st.success("Alert config loaded.")
            else:
                st.session_state.alert_cfg_form = {
                    "threshold_people": 2,
                    "threshold_seconds": 30,
                    "noise_filter_sec": 10,
                    "enabled": True,
                }
                st.warning("No config found. Using defaults.")

with right_col:
    st.subheader("Alert config")
    zone_id = st.session_state.selected_zone_id
    if not zone_id:
        st.info("Select a zone to edit alert config.")
    else:
        with st.form("alert_config_form"):
            threshold_people = st.number_input(
                "Threshold people",
                min_value=0,
                step=1,
                value=int(st.session_state.alert_cfg_form.get("threshold_people", 2)),
            )
            threshold_seconds = st.number_input(
                "Threshold seconds",
                min_value=0,
                step=1,
                value=int(st.session_state.alert_cfg_form.get("threshold_seconds", 30)),
            )
            noise_filter_sec = st.number_input(
                "Noise filter seconds",
                min_value=0,
                step=1,
                value=int(st.session_state.alert_cfg_form.get("noise_filter_sec", 10)),
            )
            enabled = st.checkbox(
                "Enabled",
                value=bool(st.session_state.alert_cfg_form.get("enabled", True)),
            )

            col_save, col_delete = st.columns(2)
            with col_save:
                submit_save = st.form_submit_button("Save config", type="primary", use_container_width=True)
            with col_delete:
                submit_delete = st.form_submit_button("Delete config", use_container_width=True)

        if submit_save:
            payload = {
                "threshold_people": int(threshold_people),
                "threshold_seconds": int(threshold_seconds),
                "noise_filter_sec": int(noise_filter_sec),
                "enabled": bool(enabled),
            }
            try:
                api_client.update_alert_config(zone_id, payload)
                st.success("Alert config saved.")
                st.session_state.alert_cfg_form = payload
            except Exception as exc:
                st.error(f"Save failed: {exc}")

        if submit_delete:
            try:
                api_client.delete_alert_config(zone_id)
                st.success("Alert config deleted.")
                st.session_state.alert_cfg_form = {
                    "threshold_people": 2,
                    "threshold_seconds": 30,
                    "noise_filter_sec": 10,
                    "enabled": True,
                }
            except Exception as exc:
                st.error(f"Delete failed: {exc}")
