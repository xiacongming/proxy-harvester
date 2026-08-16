import asyncio
import time
from typing import Optional, Tuple
from src.models.node import CanonicalNode


class TCPPingChecker:
    """异步 TCP 握手探测器，毫秒级快速筛查节点存活性与延迟"""

    def __init__(self, timeout: float = 3.0):
        self.timeout = timeout

    async def ping(self, host: str, port: int) -> Tuple[bool, Optional[float], Optional[str]]:
        """
        进行 TCP 三次握手测试
        返回: (is_success, latency_ms, error_message)
        """
        start_time = time.perf_counter()
        try:
            conn = asyncio.open_connection(host, port)
            reader, writer = await asyncio.wait_for(conn, timeout=self.timeout)
            latency_ms = (time.perf_counter() - start_time) * 1000.0
            
            # 优雅关闭连接
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            
            return True, round(latency_ms, 2), None
        except asyncio.TimeoutError:
            return False, None, "Connection timeout"
        except Exception as e:
            return False, None, str(e)

    async def check_node(self, node: CanonicalNode) -> Tuple[bool, Optional[float], Optional[str]]:
        return await self.ping(node.server, node.port)
