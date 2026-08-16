import base64
import urllib.parse
from abc import ABC, abstractmethod
from typing import List, Optional
from src.models.node import CanonicalNode


class BaseParser(ABC):
    @abstractmethod
    def can_parse(self, uri: str) -> bool:
        """检查该解析器是否能够处理该 URI"""
        pass

    @abstractmethod
    def parse(self, uri: str, source_id: Optional[int] = None) -> Optional[CanonicalNode]:
        """解析 URI 并返回统一的 CanonicalNode"""
        pass

    @staticmethod
    def safe_b64decode(s: str) -> str:
        """安全解码 Base64（兼容包含内部换行符、URL 编码、URL-safe Base64 以及缺少补位 padding 的情况）"""
        if not s:
            return ""
        s = s.strip()
        # 移除 URL 编码干扰
        if "%" in s:
            s = urllib.parse.unquote(s)
        # 彻底移除所有空白字符（\r, \n, \t, 空格）
        s = "".join(s.split())
        # 替换 URL-safe base64 字符
        s = s.replace("-", "+").replace("_", "/")
        padding = len(s) % 4
        if padding != 0:
            s += "=" * (4 - padding)
        try:
            return base64.b64decode(s.encode("utf-8")).decode("utf-8", errors="ignore")
        except Exception:
            try:
                # 容错尝试直接使用 urlsafe_b64decode
                return base64.urlsafe_b64decode(s.encode("utf-8")).decode("utf-8", errors="ignore")
            except Exception:
                return ""

    @staticmethod
    def parse_query_params(query_str: str) -> dict:
        """解析 URL query 参数为单层 dict"""
        parsed = urllib.parse.parse_qs(query_str)
        return {k: v[0] if v else "" for k, v in parsed.items()}

    @staticmethod
    def safe_unquote(text: str) -> str:
        """安全反转义 URL 编码"""
        try:
            return urllib.parse.unquote(text)
        except Exception:
            return text
