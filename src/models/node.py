import hashlib
import json
import time
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ProtocolType(str, Enum):
    SS = "ss"
    VMESS = "vmess"
    VLESS = "vless"
    TROJAN = "trojan"
    HYSTERIA2 = "hysteria2"
    HTTP = "http"
    SOCKS5 = "socks5"
    UNKNOWN = "unknown"


class NodeStatus(str, Enum):
    DISCOVERED = "discovered"  # 新发现待测试
    TESTING = "testing"        # 测试中
    ACTIVE = "active"          # 有效可用
    DEGRADED = "degraded"      # 间歇性超时或高延迟
    EXPIRED = "expired"        # 淘汰/失效


class CanonicalNode(BaseModel):
    id: Optional[int] = None
    node_hash: str = ""  # 唯一指纹识别去重
    name: str = ""
    protocol: ProtocolType = ProtocolType.UNKNOWN
    server: str
    port: int
    
    # 鉴权凭证
    password: Optional[str] = None
    uuid: Optional[str] = None
    method: Optional[str] = None  # 如 SS cipher/method, vmess security
    
    # 传输层配置
    network: str = "tcp"  # tcp, ws, grpc, http, httpupgrade, quic
    path: Optional[str] = None
    host: Optional[str] = None
    service_name: Optional[str] = None  # gRPC serviceName
    
    # TLS / Reality / 加密
    tls: bool = False
    sni: Optional[str] = None
    alpn: Optional[List[str]] = None
    fingerprint: Optional[str] = None  # chrome, firefox, ios, etc.
    allow_insecure: bool = False
    
    # Reality 专有
    reality: bool = False
    public_key: Optional[str] = None
    short_id: Optional[str] = None
    spider_x: Optional[str] = None
    
    # Hysteria2 专有
    obfs: Optional[str] = None
    obfs_password: Optional[str] = None
    auth: Optional[str] = None
    up_mbps: Optional[int] = None
    down_mbps: Optional[int] = None
    
    # 状态与测速统计
    status: NodeStatus = NodeStatus.DISCOVERED
    latency_ms: Optional[float] = None       # TCP Ping 握手延迟
    http_latency_ms: Optional[float] = None  # HTTP 真实握手可用延迟
    speed_kbps: Optional[float] = None       # 下载带宽
    country: Optional[str] = None
    country_code: Optional[str] = None
    fail_count: int = 0
    total_checks: int = 0
    success_checks: int = 0
    score: float = 0.0                       # 综合可用度得分 (0~100)
    
    # 溯源与时间戳
    source_id: Optional[int] = None
    raw_uri: Optional[str] = None
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    last_checked_at: Optional[float] = None

    def calculate_hash(self) -> str:
        """生成节点的唯一指纹，忽略节点名称的变动以准确去重"""
        core_info = {
            "protocol": self.protocol.value if isinstance(self.protocol, ProtocolType) else str(self.protocol),
            "server": self.server.strip().lower(),
            "port": self.port,
            "uuid_or_pw": self.uuid or self.password or self.auth or "",
            "method": self.method or "",
            "network": self.network.lower(),
            "path": self.path or "",
            "sni": (self.sni or "").lower(),
            "tls": self.tls,
            "reality": self.reality,
            "public_key": self.public_key or "",
            "short_id": self.short_id or "",
        }
        serialized = json.dumps(core_info, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def model_post_init(self, __context: Any) -> None:
        if not self.node_hash:
            self.node_hash = self.calculate_hash()
        if not self.name:
            self.name = f"{self.protocol.value.upper()}_{self.server}:{self.port}"
