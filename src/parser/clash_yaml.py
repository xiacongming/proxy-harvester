import re
from typing import Any, Dict, List, Optional
import yaml
from src.models.node import CanonicalNode, ProtocolType
from .base import BaseParser


class ClashYamlParser(BaseParser):
    def can_parse(self, content: str) -> bool:
        content = content.strip()
        return "proxies:" in content or "proxy-providers:" in content

    def parse(self, content: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        """对于单个节点，调用 parse_proxy_item"""
        nodes = self.parse_yaml(content, source_id)
        return nodes[0] if nodes else None

    def parse_yaml(self, content: str, source_id: Optional[int] = None) -> List[CanonicalNode]:
        nodes: List[CanonicalNode] = []
        # 1. 尝试使用标准 PyYAML 加载
        try:
            data = yaml.safe_load(content)
            if isinstance(data, dict):
                proxies = data.get("proxies", [])
                if isinstance(proxies, list):
                    for p in proxies:
                        if isinstance(p, dict):
                            node = self.parse_dict(p, source_id)
                            if node:
                                nodes.append(node)
                    if nodes:
                        return nodes
        except Exception:
            pass

        # 2. 回退机制：针对语法瑕疵（如嵌套未转义引号）的流式映射进行逐行正则抽取
        lines = content.splitlines()
        for line in lines:
            line = line.strip()
            if not line.startswith("- {"):
                continue
            try:
                # 剥离外层 - { 和 }
                inner = line[3:].rstrip("}").strip()
                p_dict = self._parse_flow_mapping(inner)
                if p_dict:
                    node = self.parse_dict(p_dict, source_id)
                    if node:
                        nodes.append(node)
            except Exception:
                continue

        return nodes

    def _parse_flow_mapping(self, inner: str) -> Dict[str, Any]:
        """将 - {k1: v1, k2: v2} 容错解析为字典，免疫非标引号破坏"""
        res: Dict[str, Any] = {}
        # 匹配 key: 之后的值
        parts = re.split(r',\s*(?=[a-zA-Z0-9_\-]+:)', inner)
        for part in parts:
            if ":" not in part:
                continue
            k, v = part.split(":", 1)
            k = k.strip().strip('"\'')
            v = v.strip().strip('"\'')
            res[k] = v
        return res

    def parse_dict(self, p: Dict[str, Any], source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        try:
            raw_type = str(p.get("type", "")).lower()
            name = str(p.get("name", ""))
            server = str(p.get("server", "")).strip()
            port_val = p.get("port", 0)
            if not server or not port_val:
                return None
            port = int(port_val)

            # 传输协议 options 提取 (兼容嵌套 dict 与扁平平铺 key)
            ws_opts = p.get("ws-opts", {}) or {}
            grpc_opts = p.get("grpc-opts", {}) or {}
            ws_headers = p.get("ws-headers", {}) or {}

            # 路径
            path = ws_opts.get("path") or p.get("ws-path") or p.get("path")
            if isinstance(path, str):
                path = path.strip()
                if path and not path.startswith("/"):
                    path = "/" + path

            # Host 头
            headers = ws_opts.get("headers", {}) or {}
            host = (
                headers.get("Host")
                or headers.get("host")
                or ws_headers.get("Host")
                or ws_headers.get("host")
                or p.get("host")
            )

            # gRPC service
            service_name = (
                grpc_opts.get("grpc-service-name")
                or p.get("grpc-service-name")
                or p.get("serviceName")
                or p.get("service-name")
            )

            # 智能推断网络传输协议
            network = str(p.get("network", "")).lower()
            if not network:
                if path or ws_opts or ws_headers or "ws-path" in p:
                    network = "ws"
                elif service_name or grpc_opts:
                    network = "grpc"
                else:
                    network = "tcp"

            # TLS & SNI
            tls = bool(p.get("tls", False)) or raw_type in ("trojan", "hysteria2", "hy2")
            sni = p.get("sni") or p.get("servername") or p.get("peer") or host or server
            alpn = p.get("alpn")
            if isinstance(alpn, str):
                alpn = [x.strip() for x in alpn.split(",") if x.strip()]

            allow_insecure = bool(p.get("skip-cert-verify", False))
            fingerprint = p.get("client-fingerprint") or p.get("fingerprint")

            if raw_type == "ss":
                return CanonicalNode(
                    name=name or f"SS_{server}:{port}",
                    protocol=ProtocolType.SS,
                    server=server,
                    port=port,
                    method=str(p.get("cipher", "")),
                    password=str(p.get("password", "")),
                    source_id=source_id,
                )
            elif raw_type == "vmess":
                return CanonicalNode(
                    name=name or f"VMess_{server}:{port}",
                    protocol=ProtocolType.VMESS,
                    server=server,
                    port=port,
                    uuid=str(p.get("uuid", "")),
                    method=str(p.get("cipher", "auto")),
                    network=network,
                    path=path,
                    host=host,
                    service_name=service_name,
                    tls=tls,
                    sni=sni,
                    alpn=alpn,
                    allow_insecure=allow_insecure,
                    source_id=source_id,
                )
            elif raw_type == "vless":
                reality_opts = p.get("reality-opts", {}) or {}
                is_reality = bool(reality_opts)
                public_key = reality_opts.get("public-key") or p.get("public-key") or p.get("pbk")
                short_id = reality_opts.get("short-id") or p.get("short-id") or p.get("sid")

                return CanonicalNode(
                    name=name or f"VLESS_{server}:{port}",
                    protocol=ProtocolType.VLESS,
                    server=server,
                    port=port,
                    uuid=str(p.get("uuid", "")),
                    network=network,
                    path=path,
                    host=host,
                    service_name=service_name,
                    tls=tls or is_reality,
                    reality=is_reality,
                    public_key=public_key,
                    short_id=short_id,
                    sni=sni,
                    alpn=alpn,
                    fingerprint=fingerprint,
                    allow_insecure=allow_insecure,
                    source_id=source_id,
                )
            elif raw_type == "trojan":
                return CanonicalNode(
                    name=name or f"Trojan_{server}:{port}",
                    protocol=ProtocolType.TROJAN,
                    server=server,
                    port=port,
                    password=str(p.get("password", "")),
                    network=network,
                    path=path,
                    host=host,
                    service_name=service_name,
                    tls=True,
                    sni=sni,
                    alpn=alpn,
                    allow_insecure=allow_insecure,
                    source_id=source_id,
                )
            elif raw_type in ("hysteria2", "hy2"):
                return CanonicalNode(
                    name=name or f"Hy2_{server}:{port}",
                    protocol=ProtocolType.HYSTERIA2,
                    server=server,
                    port=port,
                    auth=str(p.get("password", "") or p.get("auth", "")),
                    password=str(p.get("password", "") or p.get("auth", "")),
                    network="quic",
                    tls=True,
                    sni=sni,
                    alpn=alpn or ["h3"],
                    obfs=p.get("obfs"),
                    obfs_password=p.get("obfs-password") or p.get("obfs_password"),
                    allow_insecure=allow_insecure,
                    source_id=source_id,
                )
            elif raw_type in ("http", "socks5"):
                proto = ProtocolType.HTTP if raw_type == "http" else ProtocolType.SOCKS5
                return CanonicalNode(
                    name=name or f"{raw_type.upper()}_{server}:{port}",
                    protocol=proto,
                    server=server,
                    port=port,
                    password=p.get("password"),
                    source_id=source_id,
                )
        except Exception:
            return None
        return None
