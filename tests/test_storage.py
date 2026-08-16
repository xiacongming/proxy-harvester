import os
import tempfile
import pytest
from src.models.node import CanonicalNode, NodeStatus, ProtocolType
from src.models.source import HarvestSource, SourceStatus, SourceType
from src.storage.db import DatabaseManager
from src.storage.node_repo import NodeRepository


@pytest.fixture
def temp_repo():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = DatabaseManager(db_path=path)
    repo = NodeRepository(db=db)
    yield repo
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def test_node_crud_and_deduplication(temp_repo):
    node1 = CanonicalNode(
        name="Node-1",
        protocol=ProtocolType.SS,
        server="1.1.1.1",
        port=8388,
        method="aes-128-gcm",
        password="pass",
        latency_ms=80.5,
        status=NodeStatus.ACTIVE,
    )
    node_id = temp_repo.upsert_node(node1)
    assert node_id > 0

    fetched = temp_repo.get_node_by_id(node_id)
    assert fetched is not None
    assert fetched.server == "1.1.1.1"
    assert fetched.latency_ms == 80.5
    assert fetched.status == NodeStatus.ACTIVE

    # 再次插入同 hash 节点（更新属性但保留历史）
    node1_updated = CanonicalNode(
        name="Node-1-Renamed",
        protocol=ProtocolType.SS,
        server="1.1.1.1",
        port=8388,
        method="aes-128-gcm",
        password="pass",
        latency_ms=65.2,
        status=NodeStatus.ACTIVE,
    )
    node_id2 = temp_repo.upsert_node(node1_updated)
    assert node_id2 == node_id

    # 查验更新
    fetched_updated = temp_repo.get_node_by_id(node_id)
    assert fetched_updated.name == "Node-1-Renamed"
    assert fetched_updated.latency_ms == 65.2


def test_query_and_stats(temp_repo):
    nodes = [
        CanonicalNode(name="Active-1", protocol=ProtocolType.VMESS, server="2.2.2.1", port=443, uuid="u1", latency_ms=120.0, status=NodeStatus.ACTIVE, score=85.0),
        CanonicalNode(name="Active-2", protocol=ProtocolType.VLESS, server="2.2.2.2", port=443, uuid="u2", latency_ms=60.0, status=NodeStatus.ACTIVE, score=95.0),
        CanonicalNode(name="Degraded", protocol=ProtocolType.TROJAN, server="2.2.2.3", port=443, password="p", latency_ms=1800.0, status=NodeStatus.DEGRADED, score=20.0),
        CanonicalNode(name="Expired", protocol=ProtocolType.SS, server="2.2.2.4", port=8388, password="p", method="aes-128-gcm", status=NodeStatus.EXPIRED, score=0.0),
    ]
    temp_repo.save_nodes_batch(nodes)

    # 筛选测试
    active_nodes, count = temp_repo.query_nodes(status="active", order_by="score", desc=True)
    assert count == 2
    assert active_nodes[0].name == "Active-2"  # 95.0 > 85.0

    # 统计信息
    stats = temp_repo.get_stats()
    assert stats["total_nodes"] == 4
    assert stats["active_nodes"] == 2
    assert stats["degraded_nodes"] == 1
    assert stats["expired_nodes"] == 1
    assert stats["avg_active_latency_ms"] == 90.0  # (120 + 60) / 2


def test_source_management(temp_repo):
    initial_count = len(temp_repo.list_sources())
    src = HarvestSource(
        name="Test Subscription",
        url_or_path="https://example.com/sub",
        source_type=SourceType.SUBSCRIPTION,
    )
    src_id = temp_repo.add_source(src)
    assert src_id > 0

    sources = temp_repo.list_sources()
    assert len(sources) == initial_count + 1
    new_src = next(s for s in sources if s.id == src_id)
    assert new_src.name == "Test Subscription"

    # 更新统计
    temp_repo.update_source_stats(src_id, total_found=50, valid_count=40)
    sources_updated = temp_repo.list_sources()
    updated_src = next(s for s in sources_updated if s.id == src_id)
    assert updated_src.total_nodes_found == 50
    assert updated_src.valid_nodes_count == 40
    assert updated_src.health_ratio == 0.8
