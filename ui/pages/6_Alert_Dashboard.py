"""Alert dashboard with live stream and history."""
from __future__ import annotations

from typing import Dict, List, Optional

import streamlit as st

from utils.api_client import api_client
from utils.config import settings


st.set_page_config(
    page_title="Alert Dashboard",
    page_icon="A",
    layout="wide",
)

st.title("Alert Dashboard")
st.markdown("---")


def load_cameras() -> List[Dict]:
    try:
        return api_client.list_cameras()
    except Exception as exc:
        st.error(f"Failed to load cameras: {exc}")
        return []


def filter_by_camera(items: List[Dict], camera_id: Optional[int]) -> List[Dict]:
    if camera_id is None:
        return items
    return [item for item in items if item.get("camera_id") == camera_id]


def render_live_stream(camera_id: Optional[int]) -> None:
    stream_url = f"{settings.api_base_url}/alerts/stream"
    camera_filter = "" if camera_id is None else str(camera_id)
    html = f"""
<!doctype html>
<html>
  <head>
    <style>
      body {{
        font-family: Arial, sans-serif;
        margin: 0;
        padding: 0;
      }}
      .status {{
        font-size: 12px;
        color: #555;
        margin-bottom: 8px;
      }}
      .item {{
        border: 1px solid #e3e3e3;
        border-radius: 6px;
        padding: 8px 10px;
        margin-bottom: 8px;
        background: #fafafa;
      }}
      .item.alert {{
        border-color: #ffb3b3;
        background: #fff2f2;
      }}
      .item.recovery {{
        border-color: #b3e6b3;
        background: #f2fff2;
      }}
      .meta {{
        font-size: 12px;
        color: #666;
        margin-top: 4px;
      }}
      .muted {{
        color: #888;
      }}
    </style>
  </head>
  <body>
    <div class="status" id="alert-status">Connecting...</div>
    <div id="alert-list"></div>
    <script>
      const url = "{stream_url}";
      const cameraFilter = "{camera_filter}";
      const maxItems = 50;
      const list = document.getElementById("alert-list");
      const status = document.getElementById("alert-status");
      const source = new EventSource(url);

      function setStatus(text) {{
        status.textContent = text;
      }}

      function addItem(payload) {{
        if (cameraFilter && String(payload.camera_id) !== cameraFilter) {{
          return;
        }}
        const item = document.createElement("div");
        const eventType = payload.event_type || "UNKNOWN";
        item.className = "item";
        if (eventType === "ALERT") {{
          item.className += " alert";
        }} else if (eventType === "RECOVERY") {{
          item.className += " recovery";
        }}

        item.innerHTML =
          "<div><strong>" + eventType + "</strong> | zone=" + (payload.zone_id || "") +
          " | camera=" + (payload.camera_id ?? "") + "</div>" +
          "<div class='meta'>count=" + (payload.actual_count ?? "") +
          " / threshold=" + (payload.threshold_people ?? "") +
          " | at " + (payload.timestamp || "") + "</div>";

        list.prepend(item);
        while (list.children.length > maxItems) {{
          list.removeChild(list.lastChild);
        }}
      }}

      source.onopen = () => {{
        setStatus("Connected");
      }};

      source.onerror = () => {{
        setStatus("Disconnected - retrying...");
      }};

      source.onmessage = (event) => {{
        try {{
          const payload = JSON.parse(event.data);
          addItem(payload);
        }} catch (err) {{
          console.error(err);
        }}
      }};
    </script>
  </body>
</html>
"""
    st.components.v1.html(html, height=520, scrolling=True)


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

    history_limit = st.slider("History limit", min_value=50, max_value=500, value=150, step=50)


left_col, right_col = st.columns([2, 3])

with right_col:
    st.subheader("Live alerts (SSE)")
    render_live_stream(selected_camera_id)

with left_col:
    st.subheader("Active alerts")
    if st.button("Reload active alerts", use_container_width=True):
        try:
            active = api_client.list_active_alerts()
            active = filter_by_camera(active, selected_camera_id)
            st.dataframe(active, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Failed to load active alerts: {exc}")

    st.markdown("---")
    st.subheader("Alert history")
    if st.button("Reload history", use_container_width=True):
        try:
            history = api_client.list_alert_history(limit=history_limit)
            history = filter_by_camera(history, selected_camera_id)
            st.dataframe(history, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Failed to load alert history: {exc}")

    st.markdown("---")
    st.subheader("Stats")
    if st.button("Reload stats", use_container_width=True):
        try:
            stats = api_client.get_alert_stats()
            st.json(stats)
        except Exception as exc:
            st.error(f"Failed to load stats: {exc}")
