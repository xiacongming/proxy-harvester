import time
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    SUBSCRIPTION = "subscription"  # Base64 或 Clash YAML 订阅 URL
    WEB_PAGE = "web_page"          # 网页 HTML 爬虫
    STATIC_TEXT = "static_text"    # 静态文本 / 单节点 URI 列表
    LOCAL_FILE = "local_file"      # 本地文件


class SourceStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"
    ERROR = "error"


class HarvestSource(BaseModel):
    id: Optional[int] = None
    name: str
    url_or_path: str
    source_type: SourceType = SourceType.SUBSCRIPTION
    status: SourceStatus = SourceStatus.ACTIVE
    
    # 调度与质量统计
    interval_seconds: int = 7200   # 抓取间隔（默认 2 小时）
    last_harvest_at: Optional[float] = None
    last_error: Optional[str] = None
    
    # 质量评估
    total_nodes_found: int = 0
    valid_nodes_count: int = 0
    health_ratio: float = 0.0      # 有效率 (valid / total)
    
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
