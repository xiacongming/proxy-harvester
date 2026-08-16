from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Response
from pydantic import BaseModel
from src.checker.pool_checker import PoolChecker
from src.core.runner import core_runner
from src.exporter.clash import ClashExporter
from src.exporter.controller import exporter_controller
from src.exporter.singbox import SingboxExporter
from src.harvester.scheduler import harvest_scheduler
from src.models.node import CanonicalNode, NodeStatus
from src.models.source import HarvestSource, SourceStatus, SourceType
from src.parser.manager import parser_manager
from src.storage.node_repo import node_repo
from src.system.proxy_win import WindowsSystemProxy

router = APIRouter(prefix="/api")
clash_exporter = ClashExporter()
singbox_exporter = SingboxExporter()
pool_checker = PoolChecker()


class AddSourceRequest(BaseModel):
    name: str
    url_or_path: str
    source_type: SourceType = SourceType.SUBSCRIPTION
    interval_seconds: int = 7200


class ImportTextRequest(BaseModel):
    content: str
    auto_check: bool = True


class CheckNodesRequest(BaseModel):
    node_ids: Optional[List[int]] = None
    all_nodes: bool = False
    do_speed: bool = False


@router.get("/stats")
async def get_stats():
    return node_repo.get_stats()


@router.get("/nodes")
async def get_nodes(
    status: Optional[str] = None,
    protocol: Optional[str] = None,
    search: Optional[str] = None,
    order_by: str = "score",
    desc: bool = True,
    limit: int = 100,
    offset: int = 0,
):
    nodes, total = node_repo.query_nodes(
        status=status,
        protocol=protocol,
        search=search,
        order_by=order_by,
        desc=desc,
        limit=limit,
        offset=offset,
    )
    return {
        "total": total,
        "items": [n.model_dump() for n in nodes],
        "limit": limit,
        "offset": offset,
    }


@router.delete("/nodes/prune_failed")
async def prune_failed_nodes(include_degraded: bool = Query(True)):
    """一键清理并彻底删除所有连接异常、握手失败或失效的节点"""
    count = node_repo.prune_problematic_nodes(include_degraded=include_degraded)
    return {"message": f"Successfully deleted {count} problematic nodes", "count": count}


@router.delete("/nodes/{node_id}")
async def delete_single_node(node_id: int):
    ok = node_repo.delete_node(node_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Node not found")
    return {"message": "Node deleted"}


@router.post("/nodes/clear_expired")
async def clear_expired_nodes():
    count = node_repo.clear_expired_nodes()
    return {"message": f"Cleared {count} expired nodes", "count": count}


@router.get("/sources")
async def list_sources():
    sources = node_repo.list_sources()
    return [s.model_dump() for s in sources]


@router.post("/sources")
async def add_source(req: AddSourceRequest):
    source = HarvestSource(
        name=req.name,
        url_or_path=req.url_or_path,
        source_type=req.source_type,
        interval_seconds=req.interval_seconds,
    )
    source_id = node_repo.add_source(source)
    return {"message": "Source added", "id": source_id}


@router.post("/sources/preset")
async def load_preset_sources(background_tasks: BackgroundTasks):
    """一键载入内置的多个优质免费聚合订阅源并启动采集"""
    preset_sources = [
        {"name": "Anaer 活跃全协议 Clash 源 (700+ 节点)", "url_or_path": "https://raw.githubusercontent.com/anaer/Sub/main/clash.yaml", "source_type": SourceType.SUBSCRIPTION},
        {"name": "SSRSub 多协议实时聚合源", "url_or_path": "https://raw.githubusercontent.com/ssrsub/ssr/master/v2ray", "source_type": SourceType.SUBSCRIPTION},
        {"name": "Ermaozi 每日更新订阅", "url_or_path": "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt", "source_type": SourceType.SUBSCRIPTION},
        {"name": "内置预设示例节点 (离线可用)", "url_or_path": "data/sample_nodes.txt", "source_type": SourceType.LOCAL_FILE},
        {"name": "Mfuu Clash 免费聚合订阅", "url_or_path": "https://raw.githubusercontent.com/mfuu/v2ray/master/clash.yaml", "source_type": SourceType.SUBSCRIPTION},
        {"name": "Pawdroid Free Nodes 每日更新", "url_or_path": "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub", "source_type": SourceType.SUBSCRIPTION},
        {"name": "FreeFQ V2 订阅源", "url_or_path": "https://raw.githubusercontent.com/freefq/free/master/v2", "source_type": SourceType.SUBSCRIPTION},
        {"name": "日袍免费节点订阅", "url_or_path": "https://raw.githubusercontent.com/ripaojiedian/freenode/main/sub", "source_type": SourceType.SUBSCRIPTION},
    ]
    added = 0
    existing = [s.url_or_path for s in node_repo.list_sources()]
    for item in preset_sources:
        if item["url_or_path"] not in existing:
            s = HarvestSource(
                name=item["name"],
                url_or_path=item["url_or_path"],
                source_type=item["source_type"],
                interval_seconds=7200
            )
            node_repo.add_source(s)
            added += 1

    background_tasks.add_task(harvest_scheduler.harvest_all_active_sources, auto_check=False)
    return {"message": f"Added {added} preset sources, started harvesting in background", "added": added}


@router.delete("/sources/{source_id}")
async def delete_source(source_id: int):
    ok = node_repo.delete_source(source_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Source not found")
    return {"message": "Source deleted"}


@router.post("/harvest")
async def trigger_harvest(background_tasks: BackgroundTasks, auto_check: bool = True):
    """触发异步采集全部源"""
    background_tasks.add_task(harvest_scheduler.harvest_all_active_sources, auto_check=auto_check)
    return {"message": "Harvest task started in background"}


@router.post("/import_text")
async def import_text(req: ImportTextRequest):
    """直接导入纯文本 / 订阅 URI 字符串"""
    nodes = parser_manager.parse_raw_content(req.content)
    if not nodes:
        return {"message": "No valid nodes found in content", "count": 0}

    if req.auto_check:
        checked_nodes = await pool_checker.check_all(nodes, do_speed=False)
        saved = node_repo.save_nodes_batch(checked_nodes)
    else:
        saved = node_repo.save_nodes_batch(nodes)

    return {"message": f"Imported {len(nodes)} nodes, {saved} saved/updated", "count": saved}


@router.post("/check")
async def trigger_check(req: CheckNodesRequest):
    """触发指定或全量节点测速"""
    nodes_to_check: List[CanonicalNode] = []
    if req.all_nodes:
        nodes_to_check, _ = node_repo.query_nodes(limit=1000)
    elif req.node_ids:
        for nid in req.node_ids:
            n = node_repo.get_node_by_id(nid)
            if n:
                nodes_to_check.append(n)
    else:
        # 默认测试 active 和 discovered 状态节点
        nodes_to_check, _ = node_repo.query_nodes(limit=200)

    if not nodes_to_check:
        return {"message": "No nodes to check", "checked": 0}

    results = await pool_checker.check_all(nodes_to_check, do_speed=req.do_speed)
    saved = node_repo.save_nodes_batch(results)
    return {
        "message": f"Checked {len(results)} nodes",
        "checked": len(results),
        "active": len([n for n in results if n.status == NodeStatus.ACTIVE]),
        "saved": saved,
    }


@router.get("/export/clash")
async def export_clash(active_only: bool = True):
    status = "active" if active_only else None
    nodes, _ = node_repo.query_nodes(status=status, limit=1000)
    yaml_content = clash_exporter.export_full_config(nodes)
    return Response(
        content=yaml_content,
        media_type="application/x-yaml",
        headers={"Content-Disposition": 'attachment; filename="clash_proxies.yaml"'},
    )


@router.get("/export/singbox")
async def export_singbox(active_only: bool = True):
    status = "active" if active_only else None
    nodes, _ = node_repo.query_nodes(status=status, limit=1000)
    json_config = singbox_exporter.export_full_config(nodes)
    return json_config


@router.post("/export/save")
async def save_export_files():
    nodes, _ = node_repo.query_nodes(status="active", limit=1000)
    sb_path = exporter_controller.export_singbox_file(nodes)
    clash_path = exporter_controller.export_clash_file(nodes)
    return {
        "message": "Export files written successfully",
        "singbox_file": sb_path,
        "clash_file": clash_path,
    }


# ================== 一键 VPN / 系统代理服务 ==================

@router.get("/service/status")
async def get_service_status():
    return core_runner.get_status()


@router.post("/service/connect/{node_id}")
async def connect_node(node_id: int, enable_system_proxy: bool = True):
    node = node_repo.get_node_by_id(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")

    res = await core_runner.connect_node(node, enable_system_proxy=enable_system_proxy)
    if not res.get("success"):
        return Response(content=f'{{"success": false, "message": "{res.get("message", "Failed to connect")}"}}', media_type="application/json", status_code=400)
    return res


@router.post("/service/auto_connect")
async def auto_connect(enable_system_proxy: bool = True):
    """一键智能优选并连接"""
    res = await core_runner.auto_connect_best_node(enable_system_proxy=enable_system_proxy)
    if not res.get("success"):
        return Response(content=f'{{"success": false, "message": "{res.get("message", "Failed to find working node")}"}}', media_type="application/json", status_code=400)
    return res


@router.post("/service/mode")
async def set_service_mode(mode: str = Query("system_proxy", pattern="^(system_proxy|tun)$")):
    """设置代理运行模式: 'system_proxy' (系统代理) 或 'tun' (虚拟网卡全局真VPN)"""
    res = await core_runner.set_mode(mode)
    return res


@router.post("/service/toggle_proxy")
async def toggle_system_proxy(enable: Optional[bool] = None):
    """单独开关或切换 Windows 系统代理"""
    if enable is None:
        new_state = not WindowsSystemProxy.is_proxy_enabled()
    else:
        new_state = enable

    if new_state:
        ok = WindowsSystemProxy.enable_proxy("127.0.0.1", core_runner.mixed_port)
    else:
        ok = WindowsSystemProxy.disable_proxy()

    return {
        "success": ok,
        "system_proxy_enabled": WindowsSystemProxy.is_proxy_enabled(),
        "message": f"Windows 系统代理已{'开启' if WindowsSystemProxy.is_proxy_enabled() else '关闭'}"
    }


@router.post("/service/test_google")
async def test_google_connectivity():
    """一键测试当前代理是否能成功连接 Google 并获取真实延迟"""
    import time
    import httpx

    target_url = "https://www.google.com/generate_204"
    proxy_url = f"http://127.0.0.1:{core_runner.mixed_port}"

    try:
        t0 = time.perf_counter()
        async with httpx.AsyncClient(proxy=proxy_url, timeout=5.0, verify=False) as client:
            resp = await client.get(target_url)
            rtt = round((time.perf_counter() - t0) * 1000.0, 1)

            if resp.status_code in (200, 204):
                return {
                    "success": True,
                    "latency_ms": rtt,
                    "status_code": resp.status_code,
                    "message": f"🎉 成功连接 Google！真实响应延迟: {rtt} ms"
                }
            else:
                return {
                    "success": False,
                    "latency_ms": rtt,
                    "status_code": resp.status_code,
                    "message": f"⚠️ Google 响应异常状态码: HTTP {resp.status_code} (延迟: {rtt} ms)"
                }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "❌ 无法连接 Google：请求超时或节点连接中断，建议切换其它节点"
        }


@router.post("/service/disconnect")
async def disconnect_service():
    res = await core_runner.disconnect()
    return res


@router.post("/service/install_core")
async def install_core():
    ok, msg = await core_runner.install_singbox_core()
    if not ok:
        raise HTTPException(status_code=500, detail=msg)
    return {"message": msg, "success": True}
