import asyncio
import logging
from typing import Dict, List, Optional
from src.checker.pool_checker import PoolChecker
from src.models.node import CanonicalNode, NodeStatus
from src.models.source import HarvestSource, SourceStatus
from src.parser.manager import parser_manager
from src.storage.node_repo import node_repo
from .fetcher import SourceFetcher

logger = logging.getLogger(__name__)


class HarvestScheduler:
    """采集调度器：负责定期从源拉取、解析、测速并入库"""

    def __init__(self, repo=node_repo, parser=parser_manager):
        self.repo = repo
        self.parser = parser
        self.fetcher = SourceFetcher()
        self.checker = PoolChecker()
        self._is_running = False
        self._task: Optional[asyncio.Task] = None

    async def harvest_single_source(self, source: HarvestSource, auto_check: bool = True) -> Dict[str, int]:
        """抓取单个源并处理"""
        logger.info(f"Starting harvest for source: {source.name} ({source.url_or_path})")
        ok, content, err = await self.fetcher.fetch(source)
        if not ok or not content:
            logger.warning(f"Failed to fetch source {source.name}: {err}")
            if source.id:
                self.repo.update_source_stats(source.id, 0, 0, error=err)
            return {"found": 0, "valid": 0}

        # 解析与标准化
        nodes = self.parser.parse_raw_content(content, source_id=source.id)
        total_found = len(nodes)
        logger.info(f"Source {source.name} parsed {total_found} raw nodes")

        if not nodes:
            if source.id:
                self.repo.update_source_stats(source.id, 0, 0, error="No valid nodes found")
            return {"found": 0, "valid": 0}

        # 快速并发测速
        if auto_check:
            checked_nodes = await self.checker.check_all(nodes, do_speed=False)
            valid_nodes = [n for n in checked_nodes if n.status == NodeStatus.ACTIVE]
        else:
            checked_nodes = nodes
            valid_nodes = nodes

        # 入库去重保存
        saved_count = self.repo.save_nodes_batch(checked_nodes)
        valid_count = len(valid_nodes)

        if source.id:
            self.repo.update_source_stats(source.id, total_found, valid_count, error=None)

        logger.info(f"Source {source.name} completed: {total_found} found, {valid_count} active, {saved_count} saved")
        return {"found": total_found, "valid": valid_count, "saved": saved_count}

    async def harvest_all_active_sources(self, auto_check: bool = True) -> Dict[str, int]:
        """抓取所有处于激活状态的源"""
        sources = self.repo.list_sources()
        active_sources = [s for s in sources if s.status == SourceStatus.ACTIVE]
        total_found = 0
        total_valid = 0
        total_saved = 0

        for s in active_sources:
            res = await self.harvest_single_source(s, auto_check=auto_check)
            total_found += res.get("found", 0)
            total_valid += res.get("valid", 0)
            total_saved += res.get("saved", 0)

        return {"total_found": total_found, "total_valid": total_valid, "total_saved": total_saved}


harvest_scheduler = HarvestScheduler()
