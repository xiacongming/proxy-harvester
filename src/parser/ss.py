import urllib.parse
from typing import Optional
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class ShadowsocksParser(BaseParser):
    def can_parse(self, uri: str) -> bool:
        return uri.strip().lower().startswith("ss://")

    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            uri = uri.strip()
            name = ""
            if "#" in uri:
                uri_part, fragment = uri.split("#", 1)
                name = self.safe_unquote(fragment)
            else:
                uri_part = uri

            # 剥离 ss://
            raw = uri_part[5:]

            method = None
            password = None
            server = None
            port = None

            if "@" in raw:
                # SIP002 格式: ss://BASE64(method:password)@server:port?params
                user_info, host_part = raw.split("@", 1)
                
                # 解码 user_info
                decoded_user = self.safe_b64decode(user_info)
                if ":" in decoded_user:
                    method, password = decoded_user.split(":", 1)
                elif ":" in user_info:
                    method, password = user_info.split(":", 1)
                else:
                    return None

                # 解析 host_part
                if "?" in host_part:
                    host_port, _ = host_part.split("?", 1)
                else:
                    host_port = host_part
                
                # 兼容 IPv6
                if host_port.startswith("[") and "]" in host_port:
                    server = host_port[1:host_port.index("]")]
                    port = int(host_port[host_port.index("]") + 2:])
                elif ":" in host_port:
                    server, port_str = host_port.split(":", 1)
                    port = int(port_str)
                else:
                    return None
            else:
                # 旧版格式: ss://BASE64(method:password@server:port)
                if "?" in raw:
                    raw_b64, _ = raw.split("?", 1)
                else:
                    raw_b64 = raw
                
                decoded = self.safe_b64decode(raw_b64)
                if not decoded or "@" not in decoded:
                    return None
                
                user_info, host_port = decoded.split("@", 1)
                if ":" in user_info:
                    method, password = user_info.split(":", 1)
                else:
                    return None

                if host_port.startswith("[") and "]" in host_port:
                    server = host_port[1:host_port.index("]")]
                    port = int(host_port[host_port.index("]") + 2:])
                elif ":" in host_port:
                    server, port_str = host_port.split(":", 1)
                    port = int(port_str)
                else:
                    return None

            if not server or not port or not method:
                return None

            return CanonicalNode(
                name=name or f"SS_{server}:{port}",
                protocol=ProtocolType.SS,
                server=server,
                port=port,
                method=method,
                password=password,
                network="tcp",
                source_id=source_id,
                raw_uri=uri,
            )
        except Exception:
            return None
