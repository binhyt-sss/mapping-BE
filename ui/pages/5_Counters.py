"""Counters management and live view."""
from __future__ import annotations

from typing import Dict, List, Optional

import streamlit as st

from utils.api_client import api_client
from utils.config import settings


st.set_page_config(
    page_title="Counters",
    page_icon="C",
    layout="wide",
)

st.title("Counters")
st.markdown("---")


def load_cameras() -> List[Dict]:
    try:
        return api_client.list_cameras()
    except Exception as exc:
        st.error(f"Failed to load cameras: {exc}")
        return []


def load_counting_zones(camera_id: Optional[int] = None) -> List[Dict]:
    try:
        zones = api_client.list_zones(camera_id)
    except Exception as exc:
        st.error(f"Failed to load zones: {exc}")
        return []
    return [zone for zone in zones if zone.get("zone_type") == "counting_item"]


def render_live_counters(camera_id: Optional[int], refresh_ms: int) -> None:
    params = f"?camera_id={camera_id}" if camera_id is not None else ""
    url = f"{settings.api_base_url}/counters{params}"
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
      table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
      }}
      th, td {{
        border: 1px solid #ddd;
        padding: 6px 8px;
        text-align: left;
      }}
      th {{
        background: #f4f4f4;
      }}
      .muted {{
        color: #888;
      }}
    </style>
  </head>
  <body>
    <div class="status" id="counter-status">Loading...</div>
    <table>
      <thead>
        <tr>
          <th>Zone ID</th>
          <th>Camera</th>
          <th>Zone Name</th>
          <th>Count</th>
        </tr>
      </thead>
      <tbody id="counter-body"></tbody>
    </table>
    <script>
      const url = "{url}";
      const interval = {refresh_ms};

      function setStatus(message) {{
        const status = document.getElementById("counter-status");
        status.textContent = message;
      }}

      function renderRows(items) {{
        const tbody = document.getElementById("counter-body");
        tbody.innerHTML = "";
        if (!items || items.length === 0) {{
          const row = document.createElement("tr");
          row.innerHTML = '<td class="muted" colspan="4">No counters</td>';
          tbody.appendChild(row);
          return;
        }}
        items.forEach((item) => {{
          const row = document.createElement("tr");
          const zoneName = item.zone_name || "";
          row.innerHTML =
            "<td>" + (item.zone_id || "") + "</td>" +
            "<td>" + (item.camera_id ?? "") + "</td>" +
            "<td>" + zoneName + "</td>" +
            "<td>" + (item.count ?? 0) + "</td>";
          tbody.appendChild(row);
        }});
      }}

      async function tick() {{
        try {{
          const response = await fetch(url, {{ cache: "no-store" }});
          if (!response.ok) {{
            throw new Error("HTTP " + response.status);
          }}
          const data = await response.json();
          renderRows(data);
          const now = new Date().toLocaleTimeString();
          setStatus("Last update: " + now);
        }} catch (err) {{
          setStatus("Error: " + err.message);
        }}
      }}

      tick();
      setInterval(tick, interval);
    </script>
  </body>
</html>
"""
    st.components.v1.html(html, height=420, scrolling=True)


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

    refresh_ms = st.slider("Refresh interval (ms)", min_value=500, max_value=5000, value=1000, step=250)


left_col, right_col = st.columns([2, 3])

with right_col:
    st.subheader("Live counters (auto refresh)")
    render_live_counters(selected_camera_id, refresh_ms)

with left_col:
    st.subheader("Manage counters")
    zones = load_counting_zones(selected_camera_id)
    if not zones:
        st.info("No counting zones found.")
    else:
        zone_map = {}
        for zone in zones:
            zone_id = zone.get("zone_id", "")
            zone_name = zone.get("zone_name", "")
            label = f"{zone_id} | {zone_name}" if zone_name else zone_id
            zone_map[label] = zone_id

        action = st.selectbox("Action", ["Create", "Update", "Reset to 0", "Delete"])
        zone_label = st.selectbox("Zone", options=[""] + list(zone_map.keys()))
        count_value = st.number_input("Count", value=0, step=1)

        if st.button("Apply", use_container_width=True):
            if not zone_label:
                st.error("Please select a zone.")
            else:
                zone_id = zone_map[zone_label]
                try:
                    if action == "Create":
                        result = api_client.create_counter(zone_id, int(count_value))
                        st.success(f"Counter created: {result.get('count', 0)}")
                    elif action == "Update":
                        result = api_client.update_counter(zone_id, int(count_value))
                        st.success(f"Counter updated: {result.get('count', 0)}")
                    elif action == "Reset to 0":
                        result = api_client.update_counter(zone_id, 0)
                        st.success(f"Counter reset: {result.get('count', 0)}")
                    else:
                        api_client.delete_counter(zone_id)
                        st.success("Counter deleted.")
                except Exception as exc:
                    st.error(f"Action failed: {exc}")

    st.markdown("---")
    st.subheader("Current counters (manual)")
    if st.button("Reload counters", use_container_width=True):
        try:
            counters = api_client.list_counters(selected_camera_id)
            st.dataframe(counters, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Failed to load counters: {exc}")
