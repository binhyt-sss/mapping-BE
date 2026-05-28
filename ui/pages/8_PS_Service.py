"""
CV/PS Service Launcher
Use API v2 to resolve camera URLs and call CV service /detect/multi.
"""
from __future__ import annotations

import streamlit as st

from utils.api_client import api_client

st.title("PS Service Launcher")
st.caption("Resolve camera URLs by ID and call CV service via API v2")

# Load cameras
try:
    cameras = api_client.list_cameras()
    camera_options = {f"{cam.get('camera_name') or 'Camera'} (ID {cam['camera_id']})": cam["camera_id"] for cam in cameras}
except Exception as exc:
    st.error(f"Could not load cameras: {exc}")
    st.stop()

with st.form("ps_service_form"):
    selected = st.multiselect("Select cameras", options=list(camera_options.keys()))
    conf_thresh = st.slider("Confidence threshold", 0.0, 1.0, 0.5, 0.01)
    track_thresh = st.slider("Tracking threshold", 0.0, 1.0, 0.5, 0.01)
    max_frames = st.number_input("Max frames (-1 for unlimited)", value=-1, step=100, format="%d")
    enable_livestream = st.checkbox("Enable livestream", value=False)

    submitted = st.form_submit_button("Start CV Service")

if submitted:
    if not selected:
        st.warning("Please select at least one camera.")
        st.stop()

    camera_ids = [camera_options[label] for label in selected]
    try:
        resp = api_client.start_ps_service(
            camera_ids=camera_ids,
            conf_thresh=conf_thresh,
            track_thresh=track_thresh,
            max_frames=int(max_frames),
            enable_livestream=enable_livestream,
        )
        st.success("CV service request sent.")
        st.subheader("Response")
        st.json(resp)
        # Show job_id if present
        job_id = None
        if isinstance(resp, dict):
            job_id = resp.get("cv_response", {}).get("job_id") if isinstance(resp.get("cv_response"), dict) else resp.get("job_id")
        if job_id:
            st.info(f"Job ID: {job_id}")
    except Exception as exc:
        st.error(f"Failed to start CV service: {exc}")

st.markdown("---")
if st.button("Cancel all CV jobs"):
    try:
        resp = api_client.cancel_cv_jobs()
        st.success("Cancel request sent.")
        st.json(resp)
    except Exception as exc:
        st.error(f"Failed to cancel jobs: {exc}")
