import urllib.parse
from typing import Optional
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class Hysteria2Parser(BaseParser):
    def can_parse(self, uri: str) -> bool:
        low = uri.strip().lower()
        return low.startswith("hysteria2://") or low.startswith("hy2://")

    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            uri = uri.strip()
            name = ""
            if "#" in uri:
                uri_part, fragment = uri.split("#", 1)
                name = self.safe_unquote(fragment)
            else:
                uri_part = uri

            if uri_part.lower().startswith("hysteria2://"):
                raw = uri_part[12:]
            else:
                raw = uri_part[6:]

            if "@" not in raw:
                return None

            auth, host_and_query = raw.split("@", 1)
            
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
            sni = params.get("sni") or server
            insecure = params.get("insecure") in ("1", "true")
            obfs = params.get("obfs") or None
            obfs_password = params.get("obfs-password") or params.get("obfs_password") or None
            
            alpn_raw = params.get("alpn")
            alpn = [x.strip() for x in alpn_raw.split(",") if x.strip()] if alpn_raw else ["h3"]

            return CanonicalNode(
                name=name or f"Hy2_{server}:{port}",
                protocol=ProtocolType.HYSTERIA2,
                server=server,
                port=port,
                auth=auth,
                password=auth,
                network="quic",
                tls=True,
                sni=sni,
                alpn=alpn,
                allow_insecure=insecure,
                obfs=obfs,
                obfs_password=obfs_password,
                source_id=source_id,
                raw_uri=uri,
            )
        except Exception:
            return None
