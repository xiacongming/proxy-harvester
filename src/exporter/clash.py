from typing import Any, Dict, List, Optional
import yaml
from src.models.node import CanonicalNode, ProtocolType


class ClashExporter:
    """生成兼容 Mihomo (Clash Meta) / Clash 标准规范的 Proxies 配置"""

    def node_to_proxy_dict(self, node: CanonicalNode) -> Optional[Dict[str, Any]]:
        name = node.name or f"{node.protocol.value.upper()}_{node.server}:{node.port}"

        if node.protocol == ProtocolType.SS:
            return {
                "name": name,
                "type": "ss",
                "server": node.server,
                "port": node.port,
                "cipher": node.method,
                "password": node.password,
            }
        elif node.protocol == ProtocolType.VMESS:
            p = {
                "name": name,
                "type": "vmess",
                "server": node.server,
                "port": node.port,
                "uuid": node.uuid,
                "alterId": 0,
                "cipher": node.method or "auto",
                "network": node.network,
                "tls": node.tls,
                "skip-cert-verify": node.allow_insecure,
            }
            if node.sni:
                p["servername"] = node.sni
            if node.network == "ws":
                p["ws-opts"] = {
                    "path": node.path or "/",
                    "headers": {"Host": node.host} if node.host else {},
                }
            elif node.network == "grpc":
                p["grpc-opts"] = {
                    "grpc-service-name": node.service_name or "",
                }
            return p

        elif node.protocol == ProtocolType.VLESS:
            p = {
                "name": name,
                "type": "vless",
                "server": node.server,
                "port": node.port,
                "uuid": node.uuid,
                "network": node.network,
                "tls": node.tls,
                "skip-cert-verify": node.allow_insecure,
            }
            if node.sni:
                p["servername"] = node.sni
            if node.fingerprint:
                p["client-fingerprint"] = node.fingerprint
            if node.reality:
                p["reality-opts"] = {
                    "public-key": node.public_key or "",
                    "short-id": node.short_id or "",
                }
            if node.network == "ws":
                p["ws-opts"] = {
                    "path": node.path or "/",
                    "headers": {"Host": node.host} if node.host else {},
                }
            elif node.network == "grpc":
                p["grpc-opts"] = {
                    "grpc-service-name": node.service_name or "",
                }
            return p

        elif node.protocol == ProtocolType.TROJAN:
            p = {
                "name": name,
                "type": "trojan",
                "server": node.server,
                "port": node.port,
                "password": node.password,
                "network": node.network,
                "sni": node.sni or node.server,
                "skip-cert-verify": node.allow_insecure,
            }
            if node.alpn:
                p["alpn"] = node.alpn
            if node.network == "ws":
                p["ws-opts"] = {
                    "path": node.path or "/",
                    "headers": {"Host": node.host} if node.host else {},
                }
            return p

        elif node.protocol == ProtocolType.HYSTERIA2:
            p = {
                "name": name,
                "type": "hysteria2",
                "server": node.server,
                "port": node.port,
                "password": node.auth or node.password,
                "sni": node.sni or node.server,
                "skip-cert-verify": node.allow_insecure,
            }
            if node.alpn:
                p["alpn"] = node.alpn
            if node.obfs:
                p["obfs"] = node.obfs
                p["obfs-password"] = node.obfs_password or ""
            return p

        elif node.protocol in (ProtocolType.HTTP, ProtocolType.SOCKS5):
            return {
                "name": name,
                "type": node.protocol.value,
                "server": node.server,
                "port": node.port,
                "password": node.password or "",
            }

        return None

    def export_full_config(self, nodes: List[CanonicalNode], mixed_port: int = 7890) -> str:
        """导出完整的 Mihomo / Clash 配置文件 YAML 格式"""
        proxies = []
        proxy_names = []

        for node in nodes:
            p = self.node_to_proxy_dict(node)
            if p:
                proxies.append(p)
                proxy_names.append(p["name"])

        if not proxy_names:
            proxy_names = ["DIRECT"]

        proxy_groups = [
            {
                "name": "PROXIES",
                "type": "select",
                "proxies": ["AUTO_SPEED", *proxy_names, "DIRECT"],
            },
            {
                "name": "AUTO_SPEED",
                "type": "url-test",
                "proxies": proxy_names,
                "url": "https://cp.cloudflare.com/generate_204",
                "interval": 300,
                "tolerance": 50,
            },
            {
                "name": "FALLBACK",
                "type": "fallback",
                "proxies": proxy_names,
                "url": "https://cp.cloudflare.com/generate_204",
                "interval": 300,
            }
        ]

        config = {
            "port": mixed_port,
            "socks-port": mixed_port + 1,
            "mixed-port": mixed_port,
            "allow-lan": False,
            "mode": "rule",
            "log-level": "info",
            "proxies": proxies,
            "proxy-groups": proxy_groups,
            "rules": [
                "GEOIP,LAN,DIRECT",
                "GEOIP,CN,DIRECT",
                "MATCH,PROXIES",
            ],
        }
        return yaml.dump(config, allow_unicode=True, sort_keys=False)
