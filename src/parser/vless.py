import urllib.parse
from typing import Optional
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class VLESSParser(BaseParser):
    def can_parse(self, uri: str) -> bool:
        return uri.strip().lower().startswith("vless://")

    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            uri = uri.strip()
            name = ""
            if "#" in uri:
                uri_part, fragment = uri.split("#", 1)
                name = self.safe_unquote(fragment)
            else:
                uri_part = uri

            # vless://uuid@host:port?query
            raw = uri_part[8:]
            if "@" not in raw:
                return None

            uuid, host_and_query = raw.split("@", 1)
            
            query_str = ""
            if "?" in host_and_query:
                host_port, query_str = host_and_query.split("?", 1)
            else:
                host_port = host_and_query

            # 解析 host 和 port (兼容 IPv6)
            if host_port.startswith("[") and "]" in host_port:
                server = host_port[1:host_port.index("]")]
                port = int(host_port[host_port.index("]") + 2:])
            elif ":" in host_port:
                server, port_str = host_port.split(":", 1)
                port = int(port_str)
            else:
                return None

            params = self.parse_query_params(query_str)

            security = params.get("security", "").lower()
            is_tls = security in ("tls", "reality")
            is_reality = security == "reality"
            
            network = params.get("type", "tcp").lower()
            if network in ("httpupgrade", "ws-upgrade"):
                network = "httpupgrade"
            elif network not in ("tcp", "ws", "grpc", "http", "quic"):
                network = "tcp"

            sni = params.get("sni") or params.get("host") or None
            path = self.safe_unquote(params.get("path", "")) or None
            host = params.get("host") or None
            service_name = params.get("serviceName") or params.get("service_name") or None
            fingerprint = params.get("fp") or None
            
            public_key = params.get("pbk") or None
            short_id = params.get("sid") or None
            spider_x = params.get("spx") or None

            alpn_raw = params.get("alpn")
            alpn = [x.strip() for x in alpn_raw.split(",") if x.strip()] if alpn_raw else None

            return CanonicalNode(
                name=name or f"VLESS_{server}:{port}",
                protocol=ProtocolType.VLESS,
                server=server,
                port=port,
                uuid=uuid,
                network=network,
                path=path,
                host=host,
                service_name=service_name,
                tls=is_tls,
                reality=is_reality,
                sni=sni,
                alpn=alpn,
                fingerprint=fingerprint,
                public_key=public_key,
                short_id=short_id,
                spider_x=spider_x,
                source_id=source_id,
                raw_uri=uri,
            )
        except Exception:
            return None
