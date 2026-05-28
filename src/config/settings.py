from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_prefix="")

    # Postgres
    postgres_host: str = Field(...)
    postgres_port: int = Field(...)
    postgres_user: str = Field(...)
    postgres_password: str = Field(...)
    postgres_db: str = Field(...)
    db_pool_size: int = Field(...)
    db_max_overflow: int = Field(...)

    # Redis
    redis_host: str = Field(...)
    redis_port: int = Field(...)
    redis_db: int = Field(...)
    redis_password: str | None = Field(None)
    redis_max_connections: int = Field(...)
    track_ttl_sec: int = Field(...)

    # Kafka
    kafka_bootstrap_servers: str = Field(...)
    kafka_auto_offset_reset: str = Field(...)
    kafka_max_poll_records: int = Field(...)

    # Kafka OCR topic
    kafka_ocr_topic: str = Field(...)
    kafka_ocr_group_id: str = Field(...)

    # Kafka Counting topic
    kafka_counting_topic: str | None = Field(
        None,
        validation_alias=AliasChoices("KAFKA_COUNTING_TOPIC", "KAFKA_PERSON_TOPIC"),
    )
    kafka_counting_group_id: str | None = Field(
        None,
        validation_alias=AliasChoices("KAFKA_COUNTING_GROUP_ID", "KAFKA_GROUP_ID"),
    )

    # Kafka PS topic
    kafka_ps_topic: str | None = Field(None)
    kafka_ps_group_id: str | None = Field(None)

    # OCR service
    ocr_batch_size: int = Field(...)
    ocr_batch_outlier_threshold: float = Field(...)
    ocr_batch_majority_boost: float = Field(...)
    ocr_batch_outlier_penalty: float = Field(...)
    ocr_batch_timeout_s: int = Field(...)
    ocr_min_score_threshold: float = Field(...)

    cv_canvas_width: int = Field(...)
    cv_canvas_height: int = Field(...)

    # IoB thresholds (intersection over bbox)
    cv_iob_threshold_ocr: float = Field(...)
    cv_iob_threshold_ps: float = Field(
        ...,
        validation_alias=AliasChoices("CV_IOB_THRESHOLD_PS", "CV_IOP_THRESHOLD_PS"),
    )

    cv_service_url: str | None = Field(None)
    cv_service_log_level: str = Field(...)

    # ThingsBoard
    tb_url: str = Field(...)
    tb_mapping_access_token: str = Field(...)

    # MinIO
    minio_endpoint: str = Field(...)
    minio_access_key: str = Field(...)
    minio_secret_key: str = Field(...)
    minio_bucket: str = Field("cam")
    minio_secure: bool = Field(True)

    # Flags
    dev: bool = Field(...)

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://"
            f"{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def canvas_size(self) -> tuple[int, int]:
        return (self.cv_canvas_width, self.cv_canvas_height)


settings = Settings()
