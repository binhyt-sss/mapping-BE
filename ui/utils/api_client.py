"""API client for OCR Service API v2."""
from __future__ import annotations

from typing import Dict, List, Optional
import requests
from loguru import logger

from .config import API_V2_BASE, DEFAULT_TTL_SECONDS, settings


class OCRAPIClient:
    """Client for OCR Service API v2."""

    def __init__(self):
        """Initialize API client."""
        self.base_url = API_V2_BASE
        self.mappings_url = f"{settings.api_base_url}/api/v2/mappings"
        self.timeout = settings.request_timeout

    # ==================== Job Card Endpoints ====================

    def create_job_card(
        self,
        jobcard_id: str,
        zone_ids: List[str],
        mappings: Optional[Dict[str, str]] = None,
        ttl_seconds: Optional[int] = None,
    ) -> Dict:
        """
        Create a new job card with zones and mappings.

        Args:
            jobcard_id: Unique job card ID
            zone_ids: List of zone IDs to assign
            mappings: OCR code to FCSerial mappings (can be empty)
            ttl_seconds: TTL in seconds (default 600)

        Returns:
            Job card response
        """
        try:
            payload = {
                "jobcard_id": jobcard_id,
                "zone_ids": zone_ids or [],
                "mappings": mappings or {},
                "ttl_seconds": ttl_seconds or DEFAULT_TTL_SECONDS,
            }

            response = requests.post(
                f"{self.base_url}/jobcards",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"job_card_created jobcard_id={jobcard_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"create_job_card_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"create_job_card_failed: {e}")
            raise

    def get_job_card(self, jobcard_id: str) -> Dict:
        """
        Get job card by ID.

        Args:
            jobcard_id: Job card ID

        Returns:
            Job card data
        """
        try:
            response = requests.get(
                f"{self.base_url}/jobcards/{jobcard_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_job_card_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"get_job_card_failed: {e}")
            raise

    def list_job_cards(self) -> List[str]:
        """
        List all active job card IDs.

        Returns:
            List of job card IDs
        """
        try:
            response = requests.get(
                f"{self.base_url}/jobcards",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_job_cards_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"list_job_cards_failed: {e}")
            raise

    def update_job_card_mappings(
        self,
        jobcard_id: str,
        mappings: Dict[str, str],
        ttl_seconds: Optional[int] = None,
    ) -> Dict:
        """
        Add or update mappings in a job card (merges with existing).

        Args:
            jobcard_id: Job card ID
            mappings: New mappings to add/update
            ttl_seconds: Optional new TTL

        Returns:
            Updated job card data
        """
        try:
            payload = {"mappings": mappings}
            if ttl_seconds is not None:
                payload["ttl_seconds"] = ttl_seconds

            response = requests.put(
                f"{self.base_url}/jobcards/{jobcard_id}",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"job_card_updated jobcard_id={jobcard_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_job_card_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"update_job_card_failed: {e}")
            raise

    def delete_job_card_mapping(self, jobcard_id: str, ocr_code: str) -> None:
        """
        Delete a specific mapping from a job card.

        Args:
            jobcard_id: Job card ID
            ocr_code: OCR code to delete
        """
        try:
            response = requests.delete(
                f"{self.base_url}/jobcards/{jobcard_id}/mappings/{ocr_code}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"mapping_deleted jobcard_id={jobcard_id} ocr_code={ocr_code}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_mapping_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"delete_mapping_failed: {e}")
            raise

    def delete_job_card(self, jobcard_id: str) -> None:
        """
        Delete a job card and all its zone assignments.

        Args:
            jobcard_id: Job card ID
        """
        try:
            response = requests.delete(
                f"{self.base_url}/jobcards/{jobcard_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"job_card_deleted jobcard_id={jobcard_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_job_card_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"delete_job_card_failed: {e}")
            raise

    # ==================== OCR Mapping Endpoints ====================

    def list_mappings(self) -> Dict:
        """
        Get all OCR-to-FCSerial mappings.

        Returns:
            Dict containing mappings list and count
        """
        try:
            response = requests.get(
                self.mappings_url,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_mappings_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_mappings_failed: {e}")
            raise

    def upsert_mappings(self, mappings: List[Dict[str, str]]) -> Dict:
        """
        Add or update mappings (merges with existing entries).

        Args:
            mappings: List of mapping dicts with keys 'ocr_code' and 'fcserial'

        Returns:
            API response payload
        """
        try:
            payload = {"mappings": mappings}
            response = requests.post(
                self.mappings_url,
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"mappings_updated count={len(mappings)}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"upsert_mappings_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"upsert_mappings_failed: {e}")
            raise

    def delete_mapping(self, ocr_code: str) -> Dict:
        """
        Delete a single mapping by OCR code.

        Args:
            ocr_code: OCR code to delete

        Returns:
            API response payload
        """
        try:
            response = requests.delete(
                f"{self.mappings_url}/{ocr_code}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"mapping_deleted ocr_code={ocr_code}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_mapping_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_mapping_failed: {e}")
            raise

    def delete_mappings_by_fcserial(self, fcserial: str) -> Dict:
        """
        Delete all mappings that point to a given FCSerial.

        Args:
            fcserial: FCSerial value to remove

        Returns:
            API response payload
        """
        try:
            response = requests.delete(
                f"{self.mappings_url}/by-fcserial/{fcserial}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"mappings_deleted fcserial={fcserial}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_mappings_by_fcserial_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_mappings_by_fcserial_failed: {e}")
            raise

    def clear_mappings(self) -> Dict:
        """
        Clear all OCR mappings.

        Returns:
            API response payload
        """
        try:
            response = requests.delete(
                self.mappings_url,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info("all_mappings_cleared")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"clear_mappings_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"clear_mappings_failed: {e}")
            raise

    # ==================== Zone Management Endpoints ====================

    def assign_zone_to_jobcard(
        self,
        jobcard_id: str,
        zone_id: str,
        ttl_seconds: Optional[int] = None,
    ) -> Dict:
        """
        Assign a zone to a job card.

        Args:
            jobcard_id: Job card ID
            zone_id: Zone ID
            ttl_seconds: TTL in seconds

        Returns:
            Zone assignment response
        """
        try:
            params = {}
            if ttl_seconds is not None:
                params["ttl_seconds"] = ttl_seconds

            response = requests.post(
                f"{self.base_url}/jobcards/{jobcard_id}/zones/{zone_id}",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_assigned zone_id={zone_id} jobcard_id={jobcard_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"assign_zone_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"assign_zone_failed: {e}")
            raise

    def unassign_zone_from_jobcard(self, jobcard_id: str, zone_id: str) -> None:
        """
        Remove a zone assignment from a job card.

        Args:
            jobcard_id: Job card ID
            zone_id: Zone ID
        """
        try:
            response = requests.delete(
                f"{self.base_url}/jobcards/{jobcard_id}/zones/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_unassigned zone_id={zone_id} jobcard_id={jobcard_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"unassign_zone_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"unassign_zone_failed: {e}")
            raise

    def get_zone_jobcard(self, zone_id: str) -> Dict:
        """
        Get the job card assigned to a zone.

        Args:
            zone_id: Zone ID

        Returns:
            Zone job card assignment data
        """
        try:
            response = requests.get(
                f"{self.base_url}/zones/{zone_id}/jobcard",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_zone_jobcard_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"get_zone_jobcard_failed: {e}")
            raise

    def refresh_zone_ttl(self, zone_id: str, ttl_seconds: Optional[int] = None) -> Dict:
        """
        Refresh TTL for a zone's job card assignment.

        Args:
            zone_id: Zone ID
            ttl_seconds: New TTL in seconds

        Returns:
            Updated zone assignment data
        """
        try:
            params = {}
            if ttl_seconds is not None:
                params["ttl_seconds"] = ttl_seconds

            response = requests.post(
                f"{self.base_url}/zones/{zone_id}/refresh-ttl",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_ttl_refreshed zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"refresh_ttl_error: {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"refresh_ttl_failed: {e}")
            raise

    # ==================== Camera Endpoints ====================

    def list_cameras(self) -> List[Dict]:
        """
        List all cameras.

        Returns:
            List of camera data
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/cameras",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_cameras_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_cameras_failed: {e}")
            raise

    def start_ps_service(
        self,
        camera_ids: List[int],
        conf_thresh: float = 0.5,
        track_thresh: float = 0.5,
        max_frames: int = -1,
        enable_livestream: bool = False,
    ) -> Dict:
        """
        Call CV service start endpoint via API v2 using camera IDs.

        Args:
            camera_ids: List of camera IDs to include
            conf_thresh: Confidence threshold
            track_thresh: Tracking threshold
            max_frames: Max frames to process (-1 unlimited)
            enable_livestream: Whether to enable livestream frames
        """
        payload = {
            "stream_urls": [{"camera_id": cid} for cid in camera_ids],
            "conf_thresh": conf_thresh,
            "track_thresh": track_thresh,
            "max_frames": max_frames,
            "enable_livestream": enable_livestream,
        }

        try:
            response = requests.post(
                f"{settings.api_base_url}/api/v2/start-service-ps",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"start_ps_service_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"start_ps_service_failed: {e}")
            raise

    def cancel_cv_jobs(self) -> Dict:
        """Cancel all jobs running in CV service via API v2."""
        try:
            response = requests.post(
                f"{settings.api_base_url}/api/v2/cancel-all-jobs",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"cancel_cv_jobs_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"cancel_cv_jobs_failed: {e}")
            raise

    def create_camera(self, camera_data: Dict) -> Dict:
        """
        Create a new camera.

        Args:
            camera_data: Camera configuration data

        Returns:
            Created camera data
        """
        try:
            response = requests.post(
                f"{settings.api_base_url}/cameras",
                json=camera_data,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"camera_created camera_id={camera_data.get('camera_id')}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"create_camera_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"create_camera_failed: {e}")
            raise

    def update_camera(self, camera_id: int, camera_data: Dict) -> Dict:
        """
        Update an existing camera.

        Args:
            camera_id: Camera ID to update
            camera_data: Updated camera configuration data

        Returns:
            Updated camera data
        """
        try:
            response = requests.put(
                f"{settings.api_base_url}/cameras/{camera_id}",
                json=camera_data,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"camera_updated camera_id={camera_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_camera_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"update_camera_failed: {e}")
            raise

    def delete_camera(self, camera_id: int) -> None:
        """
        Delete a camera.

        Args:
            camera_id: Camera ID to delete
        """
        try:
            response = requests.delete(
                f"{settings.api_base_url}/cameras/{camera_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"camera_deleted camera_id={camera_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_camera_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_camera_failed: {e}")
            raise

    def get_camera_picture(self, camera_id: int, image_name: str = "1.jpg") -> bytes:
        """
        Get camera picture from MinIO.

        Args:
            camera_id: Camera ID
            image_name: Image filename (default: 1.jpg)

        Returns:
            Image bytes
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/cameras/{camera_id}/picture",
                params={"image_name": image_name},
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"camera_picture_fetched camera_id={camera_id} image={image_name}")
            return response.content
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_camera_picture_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"get_camera_picture_failed: {e}")
            raise

    def list_camera_pictures(self, camera_id: int) -> List[str]:
        """
        List all pictures for a camera.

        Args:
            camera_id: Camera ID

        Returns:
            List of image filenames
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/cameras/{camera_id}/pictures",
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("images", [])
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_camera_pictures_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_camera_pictures_failed: {e}")
            raise

    # ==================== Working Zone Endpoints ====================

    def list_zones(self, camera_id: Optional[int] = None) -> List[Dict]:
        """
        List all working zones, optionally filtered by camera_id.

        Args:
            camera_id: Optional camera ID to filter zones

        Returns:
            List of zone data
        """
        try:
            params = {}
            if camera_id is not None:
                params["camera_id"] = camera_id

            response = requests.get(
                f"{settings.api_base_url}/working-zones",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_zones_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_zones_failed: {e}")
            raise

    def list_zone_types(self) -> List[str]:
        """
        List distinct zone types.

        Returns:
            List of zone types
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/working-zones/types",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_zone_types_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_zone_types_failed: {e}")
            raise

    def create_zone(self, zone_data: Dict) -> Dict:
        """
        Create a new working zone.

        Args:
            zone_data: Zone configuration data

        Returns:
            Created zone data
        """
        try:
            response = requests.post(
                f"{settings.api_base_url}/working-zones",
                json=zone_data,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_created zone_id={zone_data.get('zone_id')}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"create_zone_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"create_zone_failed: {e}")
            raise

    def update_zone(self, zone_id: str, zone_data: Dict) -> Dict:
        """
        Update an existing working zone.

        Args:
            zone_id: Zone ID to update
            zone_data: Updated zone configuration data

        Returns:
            Updated zone data
        """
        try:
            response = requests.put(
                f"{settings.api_base_url}/working-zones/{zone_id}",
                json=zone_data,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_updated zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_zone_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"update_zone_failed: {e}")
            raise

    def delete_zone(self, zone_id: str) -> None:
        """
        Delete a working zone.

        Args:
            zone_id: Zone ID to delete
        """
        try:
            response = requests.delete(
                f"{settings.api_base_url}/working-zones/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_deleted zone_id={zone_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_zone_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_zone_failed: {e}")
            raise

    # ==================== Alert Config Endpoints ====================

    def get_alert_config(self, zone_id: str) -> Dict:
        """
        Get alert config for a zone.

        Args:
            zone_id: Zone ID

        Returns:
            Alert config payload
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/zones/{zone_id}/alert-config",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_alert_config_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"get_alert_config_failed: {e}")
            raise

    def update_alert_config(self, zone_id: str, payload: Dict) -> Dict:
        """
        Update alert config for a zone.

        Args:
            zone_id: Zone ID
            payload: Alert config payload

        Returns:
            Updated alert config payload
        """
        try:
            response = requests.put(
                f"{settings.api_base_url}/zones/{zone_id}/alert-config",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_alert_config_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"update_alert_config_failed: {e}")
            raise

    def delete_alert_config(self, zone_id: str) -> None:
        """
        Delete alert config for a zone.

        Args:
            zone_id: Zone ID
        """
        try:
            response = requests.delete(
                f"{settings.api_base_url}/zones/{zone_id}/alert-config",
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_alert_config_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_alert_config_failed: {e}")
            raise

    # ==================== Alert Dashboard Endpoints ====================

    def list_active_alerts(self) -> List[Dict]:
        """
        List active alerts.

        Returns:
            List of active alert payloads
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/alerts/active",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_active_alerts_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_active_alerts_failed: {e}")
            raise

    def list_alert_history(self, limit: int = 100) -> List[Dict]:
        """
        List alert history.

        Args:
            limit: Max number of events to return

        Returns:
            List of alert history payloads
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/alerts/history",
                params={"limit": limit},
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_alert_history_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_alert_history_failed: {e}")
            raise

    def get_alert_stats(self) -> Dict:
        """
        Get alert stats summary.

        Returns:
            Stats payload
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/alerts/stats",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"alert_stats_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"alert_stats_failed: {e}")
            raise

    # ==================== Zone Token Endpoints ====================

    def list_zone_tokens(self) -> List[Dict]:
        """
        List all zone ThingsBoard access tokens.

        Returns:
            List of zone token data
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/zone-tokens",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_zone_tokens_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_zone_tokens_failed: {e}")
            raise

    def get_zone_token(self, zone_id: str) -> Dict:
        """
        Get ThingsBoard token for a specific zone.

        Args:
            zone_id: Zone ID

        Returns:
            Zone token data
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/zone-tokens/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_zone_token_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"get_zone_token_failed: {e}")
            raise

    def create_zone_token(self, zone_id: str, tb_access_token: str, tb_device_id: Optional[str] = None) -> Dict:
        """
        Create ThingsBoard token for a zone.

        Args:
            zone_id: Zone ID
            tb_access_token: ThingsBoard access token
            tb_device_id: Optional ThingsBoard device ID

        Returns:
            Created zone token data
        """
        try:
            payload = {
                "zone_id": zone_id,
                "tb_access_token": tb_access_token,
            }
            if tb_device_id:
                payload["tb_device_id"] = tb_device_id

            response = requests.post(
                f"{settings.api_base_url}/zone-tokens",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_token_created zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"create_zone_token_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"create_zone_token_failed: {e}")
            raise

    def update_zone_token(self, zone_id: str, tb_access_token: str, tb_device_id: Optional[str] = None) -> Dict:
        """
        Update ThingsBoard token for a zone.

        Args:
            zone_id: Zone ID
            tb_access_token: ThingsBoard access token
            tb_device_id: Optional ThingsBoard device ID

        Returns:
            Updated zone token data
        """
        try:
            payload = {
                "zone_id": zone_id,
                "tb_access_token": tb_access_token,
            }
            if tb_device_id:
                payload["tb_device_id"] = tb_device_id

            response = requests.put(
                f"{settings.api_base_url}/zone-tokens/{zone_id}",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_token_updated zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_zone_token_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"update_zone_token_failed: {e}")
            raise

    def delete_zone_token(self, zone_id: str) -> None:
        """
        Delete ThingsBoard token for a zone.

        Args:
            zone_id: Zone ID to delete token for
        """
        try:
            response = requests.delete(
                f"{settings.api_base_url}/zone-tokens/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"zone_token_deleted zone_id={zone_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_zone_token_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_zone_token_failed: {e}")
            raise

    # ==================== Counter Endpoints ====================

    def list_counters(self, camera_id: Optional[int] = None) -> List[Dict]:
        """
        List counters for counting zones, optionally filtered by camera_id.

        Args:
            camera_id: Optional camera ID filter

        Returns:
            List of counter payloads
        """
        try:
            params = {}
            if camera_id is not None:
                params["camera_id"] = camera_id
            response = requests.get(
                f"{settings.api_base_url}/counters",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"list_counters_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"list_counters_failed: {e}")
            raise

    def get_counter(self, zone_id: str) -> Dict:
        """
        Get counter for a specific zone.

        Args:
            zone_id: Zone ID

        Returns:
            Counter payload
        """
        try:
            response = requests.get(
                f"{settings.api_base_url}/counters/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"get_counter_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"get_counter_failed: {e}")
            raise

    def create_counter(self, zone_id: str, count: int) -> Dict:
        """
        Create a counter for a zone.

        Args:
            zone_id: Zone ID
            count: Initial count value

        Returns:
            Counter payload
        """
        try:
            payload = {"zone_id": zone_id, "count": count}
            response = requests.post(
                f"{settings.api_base_url}/counters",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"counter_created zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"create_counter_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"create_counter_failed: {e}")
            raise

    def update_counter(self, zone_id: str, count: int) -> Dict:
        """
        Update a counter for a zone.

        Args:
            zone_id: Zone ID
            count: New count value

        Returns:
            Counter payload
        """
        try:
            payload = {"zone_id": zone_id, "count": count}
            response = requests.put(
                f"{settings.api_base_url}/counters/{zone_id}",
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"counter_updated zone_id={zone_id}")
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"update_counter_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"update_counter_failed: {e}")
            raise

    def delete_counter(self, zone_id: str) -> None:
        """
        Delete/reset a counter for a zone.

        Args:
            zone_id: Zone ID
        """
        try:
            response = requests.delete(
                f"{settings.api_base_url}/counters/{zone_id}",
                timeout=self.timeout,
            )
            response.raise_for_status()
            logger.info(f"counter_deleted zone_id={zone_id}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"delete_counter_error: {e.response.text if hasattr(e, 'response') else e}")
            raise
        except Exception as e:
            logger.error(f"delete_counter_failed: {e}")
            raise


# Create singleton instance
api_client = OCRAPIClient()
