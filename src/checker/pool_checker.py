import asyncio
import time
from typing import Callable, List, Optional
from src.config import settings
from src.models.node import CanonicalNode, NodeStatus, ProtocolType
from .tcp_ping import TCPPingChecker
from .http_check import HTTPChecker
from .speed_test import SpeedTester


class PoolChecker:
    """并发健康检查与评分引擎"""

    def __init__(
        self,
        concurrency: int = settings.checker.max_concurrency,
        tcp_timeout: float = settings.checker.tcp_timeout_seconds,
        http_timeout: float = settings.checker.http_timeout_seconds,
    ):
        self.semaphore = asyncio.Semaphore(concurrency)
        self.tcp_checker = TCPPingChecker(timeout=tcp_timeout)
        self.http_checker = HTTPChecker(target_url=settings.checker.test_url, timeout=http_timeout)
        self.speed_tester = SpeedTester(speed_test_url=settings.checker.speed_test_url)

    def calculate_score(self, node: CanonicalNode) -> float:
        """
        计算综合 QoS 得分 (0 ~ 100):
        - 延迟得分 (0 ~ 50): 延迟越低得分越高
        - 可靠性得分 (0 ~ 50): 历史成功率与连续失败惩罚
        """
        if node.status == NodeStatus.EXPIRED or node.latency_ms is None:
            return 0.0

        # 延迟得分: <= 100ms 得 50分, 1000ms 得 10分, > 2000ms 得 0分
        lat = node.latency_ms
        if lat <= 100:
            lat_score = 50.0
        elif lat >= 2000:
            lat_score = 0.0
        else:
            lat_score = max(0.0, 50.0 - (lat - 100.0) / 38.0)

        # 成功率得分
        if node.total_checks > 0:
            rate = node.success_checks / float(node.total_checks)
            rate_score = rate * 50.0
        else:
            rate_score = 40.0

        # 连续失败惩罚
        penalty = min(node.fail_count * 15.0, 50.0)
        total = max(0.0, min(100.0, lat_score + rate_score - penalty))
        return round(total, 1)

    async def check_single_node(self, node: CanonicalNode, do_speed: bool = False) -> CanonicalNode:
        async with self.semaphore:
            node.total_checks += 1
            node.last_checked_at = time.time()
            node.updated_at = time.time()

            # 阶段一：TCP 快速握手筛查
            tcp_ok, rtt, err = await self.tcp_checker.check_node(node)
            if not tcp_ok or rtt is None:
                node.fail_count += 1
                node.latency_ms = None
                node.http_latency_ms = None
                if node.fail_count >= 3:
                    node.status = NodeStatus.EXPIRED
                else:
                    node.status = NodeStatus.DEGRADED
                node.score = self.calculate_score(node)
                return node

            # TCP 握手成功
            node.latency_ms = rtt

            # 阶段二：针对 HTTP/SOCKS 协议做直接代理探测
            if node.protocol in (ProtocolType.HTTP, ProtocolType.SOCKS5):
                proxy_url = f"{node.protocol.value}://{node.server}:{node.port}"
                http_ok, http_rtt, _ = await self.http_checker.check_proxy_url(proxy_url)
                if http_ok:
                    node.http_latency_ms = http_rtt
                    node.status = NodeStatus.ACTIVE
                    node.success_checks += 1
                    node.fail_count = 0
                else:
                    node.http_latency_ms = None
                    node.status = NodeStatus.DEGRADED
                    node.fail_count += 1
            else:
                # 默认继承 TCP 延迟
                if rtt > 1500:
                    node.status = NodeStatus.DEGRADED
                else:
                    node.status = NodeStatus.ACTIVE
                node.success_checks += 1
                node.fail_count = 0

            node.score = self.calculate_score(node)
            return node

    async def check_all(
        self,
        nodes: List[CanonicalNode],
        do_speed: bool = False,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[CanonicalNode]:
        """并发批量检测所有节点"""
        total = len(nodes)
        completed = 0

        async def worker(n: CanonicalNode) -> CanonicalNode:
            nonlocal completed
            res = await self.check_single_node(n, do_speed=do_speed)
            completed += 1
            if progress_callback:
                progress_callback(completed, total)
            return res

        tasks = [worker(n) for n in nodes]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return results
