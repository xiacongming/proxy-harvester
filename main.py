import argparse
import asyncio
import sys
import uvicorn

# 兼容 Windows 默认 GBK 终端输出 UTF-8
if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.config import settings
from src.harvester.scheduler import harvest_scheduler
from src.checker.pool_checker import PoolChecker
from src.storage.node_repo import node_repo
from src.exporter.controller import exporter_controller


def run_server():
    print(f"[*] Starting ProxyHarvester Web Server on http://{settings.app.host}:{settings.app.port}")
    uvicorn.run("src.api.app:app", host=settings.app.host, port=settings.app.port, reload=settings.app.debug)


async def run_harvest():
    print("[*] Starting harvest pipeline...")
    res = await harvest_scheduler.harvest_all_active_sources(auto_check=True)
    print(f"[+] Harvest completed: {res['total_found']} found, {res['total_valid']} active, {res['total_saved']} saved.")


async def run_check():
    print("[*] Checking all active & discovered nodes...")
    nodes, _ = node_repo.query_nodes(limit=1000)
    checker = PoolChecker()
    results = await checker.check_all(nodes, do_speed=False)
    saved = node_repo.save_nodes_batch(results)
    print(f"[+] Check finished: {len(results)} tested, {saved} updated.")


def run_export():
    nodes, _ = node_repo.query_nodes(status="active", limit=1000)
    sb_path = exporter_controller.export_singbox_file(nodes)
    clash_path = exporter_controller.export_clash_file(nodes)
    print(f"[+] Exported Sing-box config: {sb_path}")
    print(f"[+] Exported Clash config: {clash_path}")


def main():
    parser = argparse.ArgumentParser(description="ProxyHarvester CLI")
    parser.add_argument("command", nargs="?", default="server", choices=["server", "harvest", "check", "export"],
                        help="Command to run: server (default), harvest, check, export")
    args = parser.parse_args()

    if args.command == "server":
        run_server()
    elif args.command == "harvest":
        asyncio.run(run_harvest())
    elif args.command == "check":
        asyncio.run(run_check())
    elif args.command == "export":
        run_export()


if __name__ == "__main__":
    main()
