import urllib.parse
from typing import Optional
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class TrojanParser(BaseParser):
    def can_parse(self, uri: str) -> bool:
        return uri.strip().lower().startswith("trojan://")

    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            uri = uri.strip()
            name = ""
            if "#" in uri:
                uri_part, fragment = uri.split("#", 1)
                name = self.safe_unquote(fragment)
            else:
                uri_part = uri

            # trojan://password@host:port?query
            raw = uri_part[9:]
            if "@" not in raw:
                return None

            password, host_and_query = raw.split("@", 1)
            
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
            network = params.get("type", "tcp").lower()
            if network not in ("tcp", "ws", "grpc", "http"):
                network = "tcp"

            sni = params.get("sni") or params.get("peer") or server
            path = self.safe_unquote(params.get("path", "")) or None
            host = params.get("host") or None
            allow_insecure = params.get("allowInsecure") in ("1", "true")
            alpn_raw = params.get("alpn")
            alpn = [x.strip() for x in alpn_raw.split(",") if x.strip()] if alpn_raw else None

            return CanonicalNode(
                name=name or f"Trojan_{server}:{port}",
                protocol=ProtocolType.TROJAN,
                server=server,
                port=port,
                password=password,
                network=network,
                path=path,
                host=host,
                tls=True,  # Trojan 强制 TLS
                sni=sni,
                alpn=alpn,
                allow_insecure=allow_insecure,
                source_id=source_id,
                raw_uri=uri,
            )
        except Exception:
            return None
