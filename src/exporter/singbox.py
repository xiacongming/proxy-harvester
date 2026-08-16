import json
from typing import Any, Dict, List, Optional
from src.models.node import CanonicalNode, ProtocolType


class SingboxExporter:
    """生成兼容 Sing-box (v1.8+) 标准规范的 JSON 配置"""

    def node_to_outbound(self, node: CanonicalNode) -> Optional[Dict[str, Any]]:
        tag = node.name or f"{node.protocol.value.upper()}_{node.server}:{node.port}"
        
        if node.protocol == ProtocolType.SS:
            return {
                "type": "shadowsocks",
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
                "method": node.method,
                "password": node.password,
            }
        elif node.protocol == ProtocolType.VMESS:
            out = {
                "type": "vmess",
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
                "uuid": node.uuid,
                "security": node.method or "auto",
            }
            if node.tls:
                out["tls"] = {
                    "enabled": True,
                    "server_name": node.sni or node.server,
                    "insecure": node.allow_insecure,
                }
                if node.alpn:
                    out["tls"]["alpn"] = node.alpn
            
            if node.network == "ws":
                out["transport"] = {
                    "type": "ws",
                    "path": node.path or "/",
                    "headers": {"Host": node.host or node.sni or node.server},
                }
            elif node.network == "grpc":
                out["transport"] = {
                    "type": "grpc",
                    "service_name": node.service_name or "",
                }
            elif node.network == "httpupgrade":
                out["transport"] = {
                    "type": "httpupgrade",
                    "path": node.path or "/",
                    "host": node.host or node.sni or node.server,
                }
            return out

        elif node.protocol == ProtocolType.VLESS:
            out = {
                "type": "vless",
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
                "uuid": node.uuid,
            }
            if node.tls or node.reality:
                tls_conf: Dict[str, Any] = {
                    "enabled": True,
                    "server_name": node.sni or node.server,
                    "insecure": node.allow_insecure,
                }
                if node.reality:
                    tls_conf["reality"] = {
                        "enabled": True,
                        "public_key": node.public_key or "",
                        "short_id": node.short_id or "",
                    }
                    if node.fingerprint:
                        tls_conf["utls"] = {
                            "enabled": True,
                            "fingerprint": node.fingerprint,
                        }
                if node.alpn:
                    tls_conf["alpn"] = node.alpn
                out["tls"] = tls_conf

            if node.network == "ws":
                out["transport"] = {
                    "type": "ws",
                    "path": node.path or "/",
                    "headers": {"Host": node.host or node.sni or node.server},
                }
            elif node.network == "grpc":
                out["transport"] = {
                    "type": "grpc",
                    "service_name": node.service_name or "",
                }
            return out

        elif node.protocol == ProtocolType.TROJAN:
            out = {
                "type": "trojan",
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
                "password": node.password,
                "tls": {
                    "enabled": True,
                    "server_name": node.sni or node.server,
                    "insecure": node.allow_insecure,
                }
            }
            if node.alpn:
                out["tls"]["alpn"] = node.alpn
            if node.network == "ws":
                out["transport"] = {
                    "type": "ws",
                    "path": node.path or "/",
                    "headers": {"Host": node.host or node.sni or node.server},
                }
            elif node.network == "grpc":
                out["transport"] = {
                    "type": "grpc",
                    "service_name": node.service_name or "",
                }
            return out

        elif node.protocol == ProtocolType.HYSTERIA2:
            out = {
                "type": "hysteria2",
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
                "password": node.auth or node.password,
                "tls": {
                    "enabled": True,
                    "server_name": node.sni or node.server,
                    "insecure": node.allow_insecure,
                    "alpn": node.alpn or ["h3"],
                }
            }
            if node.obfs:
                out["obfs"] = {
                    "type": node.obfs,
                    "password": node.obfs_password or "",
                }
            return out

        elif node.protocol in (ProtocolType.HTTP, ProtocolType.SOCKS5):
            proto = "socks" if node.protocol == ProtocolType.SOCKS5 else "http"
            out = {
                "type": proto,
                "tag": tag,
                "server": node.server,
                "server_port": node.port,
            }
            if node.password:
                out["password"] = node.password
            return out

        return None

    def export_full_config(self, nodes: List[CanonicalNode], mixed_port: int = 7890) -> Dict[str, Any]:
        """导出完整的 Sing-box 配置，内置 auto-url-test 与手动选择分组"""
        outbounds = []
        node_tags = []

        for node in nodes:
            ob = self.node_to_outbound(node)
            if ob:
                outbounds.append(ob)
                node_tags.append(ob["tag"])

        if not node_tags:
            node_tags = ["direct"]

        # 策略组设计
        selector_group = {
            "type": "selector",
            "tag": "PROXY",
            "outbounds": ["AUTO", *node_tags, "direct"],
            "default": "AUTO",
        }

        url_test_group = {
            "type": "urltest",
            "tag": "AUTO",
            "outbounds": node_tags,
            "url": "https://cp.cloudflare.com/generate_204",
            "interval": "3m",
            "tolerance": 50,
        }

        full_outbounds = [
            selector_group,
            url_test_group,
            *outbounds,
            {"type": "direct", "tag": "direct"},
            {"type": "block", "tag": "block"},
        ]

        config = {
            "log": {
                "level": "info",
                "timestamp": True,
            },
            "inbounds": [
                {
                    "type": "mixed",
                    "tag": "mixed-in",
                    "listen": "::",
                    "listen_port": mixed_port,
                    "sniff": True,
                }
            ],
            "outbounds": full_outbounds,
            "route": {
                "auto_detect_interface": True,
                "final": "PROXY",
            }
        }
        return config
