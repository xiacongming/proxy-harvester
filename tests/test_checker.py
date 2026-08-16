import asyncio
import pytest
from src.checker.pool_checker import PoolChecker
from src.models.node import CanonicalNode, NodeStatus, ProtocolType


def test_calculate_score():
    checker = PoolChecker()

    # 高质量低延迟节点
    good_node = CanonicalNode(
        server="1.1.1.1",
        port=80,
        latency_ms=50.0,
        status=NodeStatus.ACTIVE,
        total_checks=10,
        success_checks=10,
        fail_count=0,
    )
    score_good = checker.calculate_score(good_node)
    assert score_good >= 90.0

    # 高延迟节点
    slow_node = CanonicalNode(
        server="1.1.1.1",
        port=80,
        latency_ms=1800.0,
        status=NodeStatus.DEGRADED,
        total_checks=10,
        success_checks=5,
        fail_count=2,
    )
    score_slow = checker.calculate_score(slow_node)
    assert score_slow < score_good

    # 失效节点
    expired_node = CanonicalNode(
        server="1.1.1.1",
        port=80,
        latency_ms=None,
        status=NodeStatus.EXPIRED,
    )
    assert checker.calculate_score(expired_node) == 0.0


@pytest.mark.asyncio
async def test_pool_checker_batch():
    checker = PoolChecker(concurrency=5, tcp_timeout=0.5)
    # 使用未监听的本地闭合端口模拟探测超时/连接拒绝
    nodes = [
        CanonicalNode(
            name="Unreachable-1",
            protocol=ProtocolType.SS,
            server="127.0.0.1",
            port=59991,
            method="aes-128-gcm",
            password="pwd",
        ),
        CanonicalNode(
            name="Unreachable-2",
            protocol=ProtocolType.SS,
            server="127.0.0.1",
            port=59992,
            method="aes-128-gcm",
            password="pwd",
        ),
    ]

    results = await checker.check_all(nodes, do_speed=False)
    assert len(results) == 2
    assert all(n.status in (NodeStatus.DEGRADED, NodeStatus.EXPIRED) for n in results)
    assert all(n.fail_count == 1 for n in results)
