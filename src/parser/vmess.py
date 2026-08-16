import json
from typing import Optional
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class VMessParser(BaseParser):
    def can_parse(self, uri: str) -> bool:
        return uri.strip().lower().startswith("vmess://")

    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            uri = uri.strip()
            raw_b64 = uri[8:]  # 剥离 vmess://
            decoded = self.safe_b64decode(raw_b64)
            if not decoded:
                return None

            data = json.loads(decoded)
            server = str(data.get("add", "")).strip()
            port_val = data.get("port")
            if not server or port_val is None:
                return None

            port = int(port_val)
            uuid = str(data.get("id", "")).strip()
            name = str(data.get("ps", "")).strip()
            method = str(data.get("scy", "auto")).strip() or "auto"
            net = str(data.get("net", "tcp")).strip().lower()
            
            tls_val = str(data.get("tls", "")).strip().lower()
            is_tls = tls_val in ("tls", "1", "true")
            
            sni = str(data.get("sni", "")).strip() or str(data.get("host", "")).strip() or None
            path = str(data.get("path", "")).strip() or None
            host = str(data.get("host", "")).strip() or None
            alpn_raw = data.get("alpn")
            alpn = None
            if isinstance(alpn_raw, str) and alpn_raw:
                alpn = [x.strip() for x in alpn_raw.split(",") if x.strip()]
            elif isinstance(alpn_raw, list):
                alpn = [str(x) for x in alpn_raw]

            return CanonicalNode(
                name=name or f"VMess_{server}:{port}",
                protocol=ProtocolType.VMESS,
                server=server,
                port=port,
                uuid=uuid,
                method=method,
                network=net if net in ("tcp", "ws", "grpc", "http", "quic") else "tcp",
                path=path,
                host=host,
                tls=is_tls,
                sni=sni,
                alpn=alpn,
                source_id=source_id,
                raw_uri=uri,
            )
        except Exception:
            return None
