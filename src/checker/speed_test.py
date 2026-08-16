import asyncio
import time
from typing import Optional, Tuple
import httpx


class SpeedTester:
    """分块下载测速器：测试节点实际下行带宽 (KB/s)"""

    def __init__(self, speed_test_url: str = "https://speed.cloudflare.com/__down?bytes=5000000", timeout: float = 8.0):
        self.speed_test_url = speed_test_url
        self.timeout = timeout

    async def test_speed(self, proxy_url: Optional[str] = None) -> Tuple[bool, Optional[float], Optional[str]]:
        """
        分块下载测试
        返回: (is_success, speed_kbps, error_message)
        """
        start_time = time.perf_counter()
        total_bytes = 0
        try:
            async with httpx.AsyncClient(proxy=proxy_url, timeout=self.timeout, verify=False) as client:
                async with client.stream("GET", self.speed_test_url) as resp:
                    if resp.status_code != 200:
                        return False, None, f"Status code {resp.status_code}"
                    
                    async for chunk in resp.aiter_bytes():
                        total_bytes += len(chunk)
                        # 如果已耗费超过指定时间限制，提前退出计算平均速度
                        if time.perf_counter() - start_time >= self.timeout:
                            break
            
            elapsed = time.perf_counter() - start_time
            if elapsed > 0 and total_bytes > 0:
                # 计算 KB/s
                speed_kbps = (total_bytes / 1024.0) / elapsed
                return True, round(speed_kbps, 2), None
            return False, None, "No data downloaded"
        except httpx.TimeoutException:
            # 超时但有下载量也可估算速度
            elapsed = time.perf_counter() - start_time
            if elapsed > 0 and total_bytes > 0:
                speed_kbps = (total_bytes / 1024.0) / elapsed
                return True, round(speed_kbps, 2), None
            return False, None, "Speed test timed out"
        except Exception as e:
            return False, None, str(e)
