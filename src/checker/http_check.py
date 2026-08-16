import asyncio
import time
from typing import Optional, Tuple
import httpx
from src.models.node import CanonicalNode, ProtocolType


class HTTPChecker:
    """连通性测试：验证 HTTP/Socks5 节点或标准 204 端点响应"""

    def __init__(self, target_url: str = "https://cp.cloudflare.com/generate_204", timeout: float = 5.0):
        self.target_url = target_url
        self.timeout = timeout

    async def check_proxy_url(self, proxy_url: str) -> Tuple[bool, Optional[float], Optional[str]]:
        start_time = time.perf_counter()
        try:
            async with httpx.AsyncClient(proxy=proxy_url, timeout=self.timeout, verify=False) as client:
                resp = await client.get(self.target_url)
                if resp.status_code in (200, 204):
                    latency_ms = (time.perf_counter() - start_time) * 1000.0
                    return True, round(latency_ms, 2), None
                return False, None, f"HTTP status {resp.status_code}"
        except httpx.TimeoutException:
            return False, None, "HTTP check timeout"
        except Exception as e:
            return False, None, str(e)

    async def check_direct(self, host: str, port: int) -> Tuple[bool, Optional[float], Optional[str]]:
        """对于 HTTP/SOCKS 协议，直接使用 httpx 代理；对于其他协议，测试 TCP 真实连通性"""
        start_time = time.perf_counter()
        try:
            conn = asyncio.open_connection(host, port)
            reader, writer = await asyncio.wait_for(conn, timeout=self.timeout)
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            return True, round(latency_ms, 2), None
        except Exception as e:
            return False, None, str(e)
