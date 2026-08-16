import json
import time
from typing import Any, Dict, List, Optional, Tuple
from src.models.node import CanonicalNode, NodeStatus, ProtocolType
from src.models.source import HarvestSource, SourceStatus, SourceType
from .db import db_manager


class NodeRepository:
    def __init__(self, db=db_manager):
        self.db = db

    def _row_to_node(self, row) -> CanonicalNode:
        alpn = json.loads(row["alpn"]) if row["alpn"] else None
        return CanonicalNode(
            id=row["id"],
            node_hash=row["node_hash"],
            name=row["name"],
            protocol=ProtocolType(row["protocol"]),
            server=row["server"],
            port=row["port"],
            password=row["password"],
            uuid=row["uuid"],
            method=row["method"],
            network=row["network"] or "tcp",
            path=row["path"],
            host=row["host"],
            service_name=row["service_name"],
            tls=bool(row["tls"]),
            sni=row["sni"],
            alpn=alpn,
            fingerprint=row["fingerprint"],
            allow_insecure=bool(row["allow_insecure"]),
            reality=bool(row["reality"]),
            public_key=row["public_key"],
            short_id=row["short_id"],
            spider_x=row["spider_x"],
            obfs=row["obfs"],
            obfs_password=row["obfs_password"],
            auth=row["auth"],
            up_mbps=row["up_mbps"],
            down_mbps=row["down_mbps"],
            status=NodeStatus(row["status"]),
            latency_ms=row["latency_ms"],
            http_latency_ms=row["http_latency_ms"],
            speed_kbps=row["speed_kbps"],
            country=row["country"],
            country_code=row["country_code"],
            fail_count=row["fail_count"],
            total_checks=row["total_checks"],
            success_checks=row["success_checks"],
            score=row["score"],
            source_id=row["source_id"],
            raw_uri=row["raw_uri"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            last_checked_at=row["last_checked_at"],
        )

    def upsert_node(self, node: CanonicalNode) -> int:
        """插入新节点或更新已有节点（保持历史统计）"""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, fail_count, total_checks, success_checks, score, created_at FROM nodes WHERE node_hash = ?", (node.node_hash,))
            existing = cursor.fetchone()

            alpn_json = json.dumps(node.alpn) if node.alpn else None
            now = time.time()

            if existing:
                node_id = existing["id"]
                cursor.execute("""
                UPDATE nodes SET
                    name = ?,
                    protocol = ?,
                    server = ?,
                    port = ?,
                    password = ?,
                    uuid = ?,
                    method = ?,
                    network = ?,
                    path = ?,
                    host = ?,
                    service_name = ?,
                    tls = ?,
                    sni = ?,
                    alpn = ?,
                    fingerprint = ?,
                    allow_insecure = ?,
                    reality = ?,
                    public_key = ?,
                    short_id = ?,
                    spider_x = ?,
                    obfs = ?,
                    obfs_password = ?,
                    auth = ?,
                    up_mbps = ?,
                    down_mbps = ?,
                    status = ?,
                    latency_ms = ?,
                    http_latency_ms = ?,
                    speed_kbps = ?,
                    fail_count = ?,
                    total_checks = ?,
                    success_checks = ?,
                    score = ?,
                    updated_at = ?,
                    last_checked_at = ?
                WHERE id = ?
                """, (
                    node.name,
                    node.protocol.value,
                    node.server,
                    node.port,
                    node.password,
                    node.uuid,
                    node.method,
                    node.network,
                    node.path,
                    node.host,
                    node.service_name,
                    1 if node.tls else 0,
                    node.sni,
                    alpn_json,
                    node.fingerprint,
                    1 if node.allow_insecure else 0,
                    1 if node.reality else 0,
                    node.public_key,
                    node.short_id,
                    node.spider_x,
                    node.obfs,
                    node.obfs_password,
                    node.auth,
                    node.up_mbps,
                    node.down_mbps,
                    node.status.value,
                    node.latency_ms,
                    node.http_latency_ms,
                    node.speed_kbps,
                    node.fail_count,
                    node.total_checks,
                    node.success_checks,
                    node.score,
                    now,
                    node.last_checked_at,
                    node_id
                ))
                conn.commit()
                return node_id
            else:
                cursor.execute("""
                INSERT INTO nodes (
                    node_hash, name, protocol, server, port,
                    password, uuid, method, network, path, host, service_name,
                    tls, sni, alpn, fingerprint, allow_insecure,
                    reality, public_key, short_id, spider_x,
                    obfs, obfs_password, auth, up_mbps, down_mbps,
                    status, latency_ms, http_latency_ms, speed_kbps, country, country_code,
                    fail_count, total_checks, success_checks, score,
                    source_id, raw_uri, created_at, updated_at, last_checked_at
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?, ?
                )
                """, (
                    node.node_hash, node.name, node.protocol.value, node.server, node.port,
                    node.password, node.uuid, node.method, node.network, node.path, node.host, node.service_name,
                    1 if node.tls else 0, node.sni, alpn_json, node.fingerprint, 1 if node.allow_insecure else 0,
                    1 if node.reality else 0, node.public_key, node.short_id, node.spider_x,
                    node.obfs, node.obfs_password, node.auth, node.up_mbps, node.down_mbps,
                    node.status.value, node.latency_ms, node.http_latency_ms, node.speed_kbps, node.country, node.country_code,
                    node.fail_count, node.total_checks, node.success_checks, node.score,
                    node.source_id, node.raw_uri, node.created_at, now, node.last_checked_at
                ))
                conn.commit()
                return cursor.lastrowid

    def save_nodes_batch(self, nodes: List[CanonicalNode]) -> int:
        """批量保存节点并去重，返回新增或更新成功的数量"""
        count = 0
        for n in nodes:
            try:
                self.upsert_node(n)
                count += 1
            except Exception:
                pass
        return count

    def get_node_by_id(self, node_id: int) -> Optional[CanonicalNode]:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM nodes WHERE id = ?", (node_id,))
            row = cursor.fetchone()
            return self._row_to_node(row) if row else None

    def query_nodes(
        self,
        status: Optional[str] = None,
        protocol: Optional[str] = None,
        search: Optional[str] = None,
        order_by: str = "score",
        desc: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> Tuple[List[CanonicalNode], int]:
        """多条件筛选分页查询"""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            where_clauses = []
            params = []

            if status:
                where_clauses.append("status = ?")
                params.append(status)
            if protocol:
                where_clauses.append("protocol = ?")
                params.append(protocol)
            if search:
                where_clauses.append("(name LIKE ? OR server LIKE ?)")
                params.extend([f"%{search}%", f"%{search}%"])

            where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            # 总数
            cursor.execute(f"SELECT COUNT(*) as total FROM nodes {where_sql}", params)
            total = cursor.fetchone()["total"]

            # 排序字段校验
            allowed_orders = {"score", "latency_ms", "speed_kbps", "updated_at", "created_at", "fail_count"}
            col = order_by if order_by in allowed_orders else "score"
            direction = "DESC" if desc else "ASC"

            # NULLS LAST 处理
            order_sql = f"ORDER BY CASE WHEN {col} IS NULL THEN 1 ELSE 0 END, {col} {direction}"

            cursor.execute(f"SELECT * FROM nodes {where_sql} {order_sql} LIMIT ? OFFSET ?", (*params, limit, offset))
            rows = cursor.fetchall()
            nodes = [self._row_to_node(r) for r in rows]
            return nodes, total

    def delete_node(self, node_id: int) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
            conn.commit()
            return cursor.rowcount > 0

    def clear_expired_nodes(self) -> int:
        """清理已淘汰的失效节点"""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM nodes WHERE status = 'expired' OR fail_count >= 1")
            conn.commit()
            return cursor.rowcount

    def prune_problematic_nodes(self, include_degraded: bool = True) -> int:
        """一键清理所有存在连接问题、握手失败或失效的节点"""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            if include_degraded:
                cursor.execute("DELETE FROM nodes WHERE status IN ('expired', 'degraded') OR fail_count >= 1")
            else:
                cursor.execute("DELETE FROM nodes WHERE status = 'expired' OR fail_count >= 1")
            conn.commit()
            return cursor.rowcount

    def get_stats(self) -> Dict[str, Any]:
        """获取节点池全局统计信息"""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as total FROM nodes")
            total = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) as active FROM nodes WHERE status = 'active'")
            active = cursor.fetchone()["active"]

            cursor.execute("SELECT COUNT(*) as degraded FROM nodes WHERE status = 'degraded'")
            degraded = cursor.fetchone()["degraded"]

            cursor.execute("SELECT COUNT(*) as expired FROM nodes WHERE status = 'expired'")
            expired = cursor.fetchone()["expired"]

            cursor.execute("SELECT AVG(latency_ms) as avg_latency FROM nodes WHERE status = 'active' AND latency_ms IS NOT NULL")
            avg_latency_row = cursor.fetchone()
            avg_lat = avg_latency_row["avg_latency"] if avg_latency_row and avg_latency_row["avg_latency"] else 0.0

            cursor.execute("SELECT protocol, COUNT(*) as cnt FROM nodes GROUP BY protocol")
            proto_stats = {r["protocol"]: r["cnt"] for r in cursor.fetchall()}

            return {
                "total_nodes": total,
                "active_nodes": active,
                "degraded_nodes": degraded,
                "expired_nodes": expired,
                "avg_active_latency_ms": round(avg_lat, 1),
                "protocol_distribution": proto_stats,
            }

    # ================== 采集源管理 (Sources) ==================
    def add_source(self, source: HarvestSource) -> int:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            now = time.time()
            cursor.execute("""
            INSERT INTO sources (
                name, url_or_path, source_type, status, interval_seconds,
                last_harvest_at, last_error, total_nodes_found, valid_nodes_count, health_ratio,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                source.name, source.url_or_path, source.source_type.value, source.status.value, source.interval_seconds,
                source.last_harvest_at, source.last_error, source.total_nodes_found, source.valid_nodes_count, source.health_ratio,
                source.created_at, now
            ))
            conn.commit()
            return cursor.lastrowid

    def list_sources(self) -> List[HarvestSource]:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sources ORDER BY id DESC")
            rows = cursor.fetchall()
            return [
                HarvestSource(
                    id=r["id"],
                    name=r["name"],
                    url_or_path=r["url_or_path"],
                    source_type=SourceType(r["source_type"]),
                    status=SourceStatus(r["status"]),
                    interval_seconds=r["interval_seconds"],
                    last_harvest_at=r["last_harvest_at"],
                    last_error=r["last_error"],
                    total_nodes_found=r["total_nodes_found"],
                    valid_nodes_count=r["valid_nodes_count"],
                    health_ratio=r["health_ratio"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                )
                for r in rows
            ]

    def update_source_stats(self, source_id: int, total_found: int, valid_count: int, error: Optional[str] = None):
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            ratio = (valid_count / float(total_found)) if total_found > 0 else 0.0
            cursor.execute("""
            UPDATE sources SET
                last_harvest_at = ?,
                last_error = ?,
                total_nodes_found = ?,
                valid_nodes_count = ?,
                health_ratio = ?,
                updated_at = ?
            WHERE id = ?
            """, (time.time(), error, total_found, valid_count, round(ratio, 2), time.time(), source_id))
            conn.commit()

    def delete_source(self, source_id: int) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sources WHERE id = ?", (source_id,))
            conn.commit()
            return cursor.rowcount > 0


node_repo = NodeRepository()
