import asyncio
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
import httpx
from src.exporter.singbox import SingboxExporter
from src.models.node import CanonicalNode
from src.system.proxy_win import WindowsSystemProxy


class CoreRunner:
    """代理内核管理与一键连接服务 (支持 Sing-box / Mihomo 自动启动与系统代理联动)"""

    def __init__(self, bin_dir: str = "bin", data_dir: str = "data", mixed_port: int = 7890):
        self.bin_dir = Path(bin_dir)
        self.data_dir = Path(data_dir)
        self.runtime_dir = self.data_dir
        self.mixed_port = mixed_port
        self.singbox_exporter = SingboxExporter()
        self.current_process: Optional[subprocess.Popen] = None
        self.connected_node: Optional[CanonicalNode] = None
        self.mode: str = "system_proxy"  # "system_proxy" 或 "tun"
        self.bin_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def find_core_executable(self) -> Optional[Path]:
        """查找本地已安装的 sing-box 可执行文件"""
        exe_name = "sing-box.exe" if sys.platform == "win32" else "sing-box"
        local_bin = self.bin_dir / exe_name
        if local_bin.exists() and local_bin.is_file():
            return local_bin

        system_bin = shutil.which("sing-box")
        if system_bin:
            return Path(system_bin)

        return None

    async def install_singbox_core(self) -> Tuple[bool, str]:
        """自动从官方或高速镜像静默下载并安装 Sing-box 内核"""
        if self.find_core_executable():
            return True, "Sing-box core is already installed."

        version = "1.10.7"
        os_name = "windows" if sys.platform == "win32" else "linux"
        arch_name = "amd64"

        archive_name = f"sing-box-{version}-{os_name}-{arch_name}.zip"
        download_urls = [
            f"https://ghfast.top/https://github.com/SagerNet/sing-box/releases/download/v{version}/{archive_name}",
            f"https://github.com/SagerNet/sing-box/releases/download/v{version}/{archive_name}",
        ]

        for url in download_urls:
            try:
                async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        zip_path = self.bin_dir / archive_name
                        with open(zip_path, "wb") as f:
                            f.write(resp.content)

                        # 解压提取 sing-box.exe
                        with zipfile.ZipFile(zip_path, "r") as zip_ref:
                            for file in zip_ref.namelist():
                                if file.endswith("sing-box.exe") or file.endswith("sing-box"):
                                    exe_data = zip_ref.read(file)
                                    target_exe = self.bin_dir / ("sing-box.exe" if sys.platform == "win32" else "sing-box")
                                    with open(target_exe, "wb") as out_f:
                                        out_f.write(exe_data)
                                    if sys.platform != "win32":
                                        target_exe.chmod(0o755)
                                    break
                        if zip_path.exists():
                            zip_path.unlink()
                        return True, f"Sing-box v{version} installed successfully."
            except Exception as e:
                continue

        return False, "Failed to download sing-box core from GitHub mirrors."

    def generate_single_node_config(self, node: CanonicalNode, tun_mode: Optional[bool] = None) -> Dict[str, Any]:
        """为单节点生成专用的 Sing-box 运行时配置，支持系统代理与 TUN 虚拟网卡全局真 VPN 双模式"""
        use_tun = self.mode == "tun" if tun_mode is None else tun_mode
        outbound = self.singbox_exporter.node_to_outbound(node)
        if not outbound:
            raise ValueError(f"Unsupported node protocol or configuration for node: {node.name}")

        node_tag = outbound["tag"]

        inbounds = [
            {
                "type": "mixed",
                "tag": "mixed-in",
                "listen": "127.0.0.1",
                "listen_port": self.mixed_port,
                "sniff": True,
                "sniff_override_destination": False,
            }
        ]

        # 如果开启 TUN 虚拟网卡模式，注入 Layer-3 全局路由网卡
        if use_tun:
            inbounds.insert(0, {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": "singbox-tun",
                "address": ["172.19.0.1/30"],
                "auto_route": True,
                "strict_route": False,
                "stack": "system",
                "sniff": True,
                "sniff_override_destination": False,
            })

        config = {
            "log": {
                "level": "warn",
                "timestamp": True,
            },
            "dns": {
                "servers": [
                    {
                        "tag": "remote-dns",
                        "address": "tcp://8.8.8.8",
                        "detour": node_tag,
                    },
                    {
                        "tag": "local-dns",
                        "address": "223.5.5.5",
                        "detour": "direct",
                    }
                ],
                "rules": [
                    {
                        "outbound": "any",
                        "server": "local-dns",
                    }
                ],
                "strategy": "prefer_ipv4",
            },
            "inbounds": inbounds,
            "outbounds": [
                outbound,
                {"type": "direct", "tag": "direct"},
                {"type": "dns", "tag": "dns-out"},
                {"type": "block", "tag": "block"},
            ],
            "route": {
                "auto_detect_interface": True,
                "final": node_tag,
                "rules": [
                    {
                        "protocol": "dns",
                        "outbound": "dns-out",
                    },
                    {
                        "ip_is_private": True,
                        "outbound": "direct",
                    }
                ]
            }
        }
        return config

    async def connect_node(self, node: CanonicalNode, enable_system_proxy: bool = True) -> Dict[str, Any]:
        """连接到指定节点，启动内核并开启系统代理"""
        exe = self.find_core_executable()
        if not exe:
            # 尝试自动安装内核
            ok, msg = await self.install_singbox_core()
            if not ok:
                return {"success": False, "message": f"Proxy core not found. Auto-install failed: {msg}"}
            exe = self.find_core_executable()
            if not exe:
                return {"success": False, "message": "Proxy core executable not found in bin directory."}

        # 先断开已有连接
        await self.disconnect()

        # 生成运行时配置
        try:
            config_dict = self.generate_single_node_config(node)
            config_file = self.runtime_dir / "runtime_singbox.json"
            config_file.write_text(json.dumps(config_dict, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            return {"success": False, "message": f"Failed to generate config: {e}"}

        # 启动内核子进程
        try:
            cmd = [str(exe.absolute()), "run", "-c", str(config_file.absolute())]
            self.current_process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
            self.connected_node = node

            # 等待 300ms 检查进程是否正常运行
            await asyncio.sleep(0.3)
            if self.current_process.poll() is not None:
                self.current_process = None
                self.connected_node = None
                # 进程异常退出，自动删除该配置错误的失效节点
                from src.storage.node_repo import node_repo
                if node.id:
                    node_repo.delete_node(node.id)
                return {"success": False, "deleted": True, "message": f"节点 [{node.name}] 内核启动异常，已自动从节点池中删除！"}

            # 核心机制：连接后立即发起真实 HTTP 代理连通性探测 (验证是否能真正打开网页)
            is_real_working = False
            real_latency = None
            test_urls = [
                "http://connectivitycheck.gstatic.com/generate_204",
                "https://cp.cloudflare.com/generate_204",
            ]

            async with httpx.AsyncClient(proxy=f"http://127.0.0.1:{self.mixed_port}", timeout=2.5, verify=False) as client:
                for test_url in test_urls:
                    try:
                        t0 = time.perf_counter()
                        resp = await client.get(test_url)
                        if resp.status_code in (200, 204):
                            is_real_working = True
                            real_latency = round((time.perf_counter() - t0) * 1000.0, 1)
                            break
                    except Exception:
                        continue

            if not is_real_working:
                # 熔断保护：真实代理未通时自动停止内核并自动从数据库中彻底删除此失效节点
                await self.disconnect()
                from src.storage.node_repo import node_repo
                if node.id:
                    node_repo.delete_node(node.id)
                return {
                    "success": False,
                    "deleted": True,
                    "message": f"节点 [{node.name}] 真实数据通道未通 (密钥过期或 CDN 阻断)。已自动从节点池中删除！"
                }

            # 真实连通验证通过，正式启用 Windows 系统代理
            if enable_system_proxy:
                WindowsSystemProxy.enable_proxy("127.0.0.1", self.mixed_port)

            return {
                "success": True,
                "message": f"成功连接至 {node.name} (真实网络延迟: {real_latency}ms)",
                "node_name": node.name,
                "node_id": node.id,
                "port": self.mixed_port,
                "real_latency_ms": real_latency,
                "system_proxy": enable_system_proxy,
            }
        except Exception as e:
            await self.disconnect()
            from src.storage.node_repo import node_repo
            if node.id:
                node_repo.delete_node(node.id)
            return {"success": False, "deleted": True, "message": f"连接节点异常，已自动删除: {e}"}

    async def disconnect(self) -> Dict[str, Any]:
        """断开连接并关闭系统代理"""
        # 关闭系统代理
        WindowsSystemProxy.disable_proxy()

        if self.current_process:
            try:
                self.current_process.terminate()
                self.current_process.wait(timeout=1.0)
            except Exception:
                try:
                    self.current_process.kill()
                except Exception:
                    pass
            self.current_process = None

        self.connected_node = None
        return {"success": True, "message": "Disconnected successfully."}

    async def auto_connect_best_node(self, enable_system_proxy: bool = True) -> Dict[str, Any]:
        """智能一键优选：自动从节点池中快速探测出真正能够上网的最佳节点并建立连接"""
        from src.storage.node_repo import node_repo
        candidates, _ = node_repo.query_nodes(status="active", order_by="score", desc=True, limit=12)
        if not candidates:
            candidates, _ = node_repo.query_nodes(order_by="latency_ms", desc=False, limit=12)

        if not candidates:
            return {"success": False, "message": "节点池为空，请先点击【载入预设订阅源】或采集节点！"}

        for node in candidates:
            res = await self.connect_node(node, enable_system_proxy=enable_system_proxy)
            if res.get("success"):
                return {
                    "success": True,
                    "message": f"🎉 成功智能优选并连接至: {node.name} (延迟: {res.get('real_latency_ms')}ms)",
                    "node_name": node.name,
                    "node_id": node.id,
                    "real_latency_ms": res.get("real_latency_ms"),
                }

        return {
            "success": False,
            "message": "已自动探测候选节点，当前公共源免费密钥可能已过期。建议点击【并发测速】刷新或使用【快速导入】添加自有节点。"
        }

    async def set_mode(self, mode: str) -> Dict[str, Any]:
        """切换代理模式: 'system_proxy' (Windows系统代理) 或 'tun' (虚拟网卡全局真VPN)"""
        if mode not in ("system_proxy", "tun"):
            return {"success": False, "message": f"Unsupported mode: {mode}"}

        self.mode = mode
        # 如果当前正在连接中，热重载应用新模式配置
        if self.connected_node and self.current_process:
            node = self.connected_node
            enable_sys = self.mode == "system_proxy"
            res = await self.connect_node(node, enable_system_proxy=enable_sys)
            return {
                "success": res.get("success", False),
                "mode": self.mode,
                "message": f"已成功切换为 {'🛡️ TUN 虚拟网卡模式 (全局真VPN)' if mode == 'tun' else '🌐 系统代理模式'}"
            }

        return {
            "success": True,
            "mode": self.mode,
            "message": f"模式已设为 {'🛡️ TUN 虚拟网卡模式 (全局真VPN)' if mode == 'tun' else '🌐 系统代理模式'}"
        }

    def get_status(self) -> Dict[str, Any]:
        """获取当前一键连接状态"""
        is_running = self.current_process is not None and self.current_process.poll() is None
        is_proxy_on = WindowsSystemProxy.is_proxy_enabled()
        core_exe = self.find_core_executable()

        return {
            "connected": is_running,
            "mode": self.mode,
            "active_node": self.connected_node.model_dump() if self.connected_node else None,
            "system_proxy_enabled": is_proxy_on,
            "core_installed": core_exe is not None,
            "core_path": str(core_exe) if core_exe else None,
            "mixed_port": self.mixed_port,
        }


core_runner = CoreRunner()
