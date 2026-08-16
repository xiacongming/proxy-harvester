import os
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field


class AppConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8088
    debug: bool = False
    secret_key: str = "proxy-harvester-secret"


class StorageConfig(BaseModel):
    db_path: str = "data/proxy_pool.db"


class CheckerConfig(BaseModel):
    tcp_timeout_seconds: float = 3.0
    http_timeout_seconds: float = 5.0
    speed_timeout_seconds: float = 8.0
    max_concurrency: int = 100
    test_url: str = "https://cp.cloudflare.com/generate_204"
    backup_test_url: str = "http://connectivitycheck.gstatic.com/generate_204"
    speed_test_url: str = "https://speed.cloudflare.com/__down?bytes=5000000"


class HarvesterConfig(BaseModel):
    cron_schedule: str = "0 */2 * * *"
    auto_start: bool = True
    max_fetch_concurrency: int = 10


class ExporterConfig(BaseModel):
    singbox_export_path: str = "exports/singbox_config.json"
    clash_export_path: str = "exports/clash_proxies.yaml"
    mixed_port: int = 7890
    allow_lan: bool = False


class Settings(BaseModel):
    app: AppConfig = Field(default_factory=AppConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    checker: CheckerConfig = Field(default_factory=CheckerConfig)
    harvester: HarvesterConfig = Field(default_factory=HarvesterConfig)
    exporter: ExporterConfig = Field(default_factory=ExporterConfig)


def load_settings(config_file: Optional[str] = None) -> Settings:
    if config_file is None:
        config_file = os.getenv("CONFIG_FILE", "config.yaml")

    path = Path(config_file)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            return Settings(**data)
    return Settings()


settings = load_settings()
