import re
from typing import Dict, List, Optional
from src.models.node import CanonicalNode
from .base import BaseParser
from .ss import ShadowsocksParser
from .vmess import VMessParser
from .vless import VLESSParser
from .trojan import TrojanParser
from .hysteria2 import Hysteria2Parser
from .clash_yaml import ClashYamlParser


class ParserManager:
    """管理所有协议解析器，支持订阅解码、批量去重和跨格式兼容提取"""

    def __init__(self):
        self.parsers: List[BaseParser] = [
            ShadowsocksParser(),
            VMessParser(),
            VLESSParser(),
            TrojanParser(),
            Hysteria2Parser(),
        ]
        self.clash_parser = ClashYamlParser()
        # 正则用于在杂乱网页文本或 HTML 中提取节点链接
        self.uri_pattern = re.compile(
            r'(ss|vmess|vless|trojan|hysteria2|hy2)://[^\s<>"\']+',
            re.IGNORECASE
        )

    def parse_single_uri(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        uri = uri.strip()
        for parser in self.parsers:
            if parser.can_parse(uri):
                return parser.parse(uri, source_id)
        return None

    def parse_raw_content(self, content: str, source_id: Optional[int] = None) -> List[CanonicalNode]:
        """从任意文本内容（Base64订阅、Clash YAML、逐行Base64或包含节点的HTML/文本）中提取并标准化节点"""
        if not content:
            return []

        nodes: List[CanonicalNode] = []
        node_map: Dict[str, CanonicalNode] = {}

        # 1. 尝试直接解析为 Clash YAML
        if self.clash_parser.can_parse(content):
            yaml_nodes = self.clash_parser.parse_yaml(content, source_id)
            for node in yaml_nodes:
                if node.node_hash not in node_map:
                    node_map[node.node_hash] = node
            if node_map:
                return list(node_map.values())

        # 2. 尝试将整个内容进行 Base64 解码
        decoded = BaseParser.safe_b64decode(content)
        
        # 检查解码后的内容是否包含 Clash YAML
        if decoded and self.clash_parser.can_parse(decoded):
            yaml_nodes = self.clash_parser.parse_yaml(decoded, source_id)
            for node in yaml_nodes:
                if node.node_hash not in node_map:
                    node_map[node.node_hash] = node
            if node_map:
                return list(node_map.values())

        # 待处理的候选文本列表（包含解码后与原始文本）
        candidate_texts = [decoded, content] if decoded and decoded != content else [content]

        for text in candidate_texts:
            if not text:
                continue

            lines = text.splitlines()
            for line in lines:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                # 尝试直接解析 URI
                node = self.parse_single_uri(line, source_id)
                if node and node.node_hash not in node_map:
                    node_map[node.node_hash] = node
                    continue

                # 尝试对该行单独进行 Base64 解码
                if not line.startswith(("ss://", "vmess://", "vless://", "trojan://", "hy2://", "hysteria2://")):
                    single_decoded = BaseParser.safe_b64decode(line)
                    if single_decoded:
                        sub_node = self.parse_single_uri(single_decoded, source_id)
                        if sub_node and sub_node.node_hash not in node_map:
                            node_map[sub_node.node_hash] = sub_node

            # 如果逐行提取后有结果，或者尝试正则提取
            for match in self.uri_pattern.finditer(text):
                uri = match.group(0)
                node = self.parse_single_uri(uri, source_id)
                if node and node.node_hash not in node_map:
                    node_map[node.node_hash] = node

        return list(node_map.values())


# 全局单例
parser_manager = ParserManager()
