import os
import sqlite3
from pathlib import Path
from src.config import settings


class DatabaseManager:
    def __init__(self, db_path: str = settings.storage.db_path):
        self.db_path = db_path
        self._ensure_db_dir()
        self.init_schema()

    def _ensure_db_dir(self):
        p = Path(self.db_path)
        p.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def init_schema(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # 1. 采集源表
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url_or_path TEXT NOT NULL,
                source_type TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                interval_seconds INTEGER DEFAULT 7200,
                last_harvest_at REAL,
                last_error TEXT,
                total_nodes_found INTEGER DEFAULT 0,
                valid_nodes_count INTEGER DEFAULT 0,
                health_ratio REAL DEFAULT 0.0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );
            """)

            # 2. 节点表
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                node_hash TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                protocol TEXT NOT NULL,
                server TEXT NOT NULL,
                port INTEGER NOT NULL,
                
                password TEXT,
                uuid TEXT,
                method TEXT,
                
                network TEXT DEFAULT 'tcp',
                path TEXT,
                host TEXT,
                service_name TEXT,
                
                tls INTEGER DEFAULT 0,
                sni TEXT,
                alpn TEXT,
                fingerprint TEXT,
                allow_insecure INTEGER DEFAULT 0,
                
                reality INTEGER DEFAULT 0,
                public_key TEXT,
                short_id TEXT,
                spider_x TEXT,
                
                obfs TEXT,
                obfs_password TEXT,
                auth TEXT,
                up_mbps INTEGER,
                down_mbps INTEGER,
                
                status TEXT DEFAULT 'discovered',
                latency_ms REAL,
                http_latency_ms REAL,
                speed_kbps REAL,
                country TEXT,
                country_code TEXT,
                fail_count INTEGER DEFAULT 0,
                total_checks INTEGER DEFAULT 0,
                success_checks INTEGER DEFAULT 0,
                score REAL DEFAULT 0.0,
                
                source_id INTEGER,
                raw_uri TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                last_checked_at REAL,
                FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE SET NULL
            );
            """)

            # 索引加速查询
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodes_hash ON nodes(node_hash);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodes_status ON nodes(status);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodes_protocol ON nodes(protocol);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodes_latency ON nodes(latency_ms);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_nodes_score ON nodes(score);")
            conn.commit()

            # 首次启动若无采集源，注入开箱即用的预设源
            cursor.execute("SELECT COUNT(*) as cnt FROM sources")
            if cursor.fetchone()["cnt"] == 0:
                import time
                now = time.time()
                default_sources = [
                    ("Anaer 活跃全协议 Clash 源 (700+ 节点)", "https://raw.githubusercontent.com/anaer/Sub/main/clash.yaml", "subscription"),
                    ("SSRSub 多协议实时聚合源", "https://raw.githubusercontent.com/ssrsub/ssr/master/v2ray", "subscription"),
                    ("Ermaozi 每日更新订阅", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt", "subscription"),
                    ("内置预设示例节点 (离线可用)", "data/sample_nodes.txt", "local_file"),
                ]
                for name, url, stype in default_sources:
                    cursor.execute("""
                    INSERT INTO sources (
                        name, url_or_path, source_type, status, interval_seconds, created_at, updated_at
                    ) VALUES (?, ?, ?, 'active', 7200, ?, ?)
                    """, (name, url, stype, now, now))
                conn.commit()


db_manager = DatabaseManager()
