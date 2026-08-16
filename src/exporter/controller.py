import json
from pathlib import Path
from typing import List, Optional
import httpx
from src.config import settings
from src.models.node import CanonicalNode
from .singbox import SingboxExporter
from .clash import ClashExporter


class ExporterController:
    """负责将节点导出到本地文件，或通知本地内核进行热重载"""

    def __init__(self):
        self.singbox_exporter = SingboxExporter()
        self.clash_exporter = ClashExporter()

    def export_singbox_file(self, nodes: List[CanonicalNode], out_path: Optional[str] = None) -> str:
        path_str = out_path or settings.exporter.singbox_export_path
        path = Path(path_str)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        config = self.singbox_exporter.export_full_config(nodes, mixed_port=settings.exporter.mixed_port)
        content = json.dumps(config, indent=2, ensure_ascii=False)
        path.write_text(content, encoding="utf-8")
        return str(path.absolute())

    def export_clash_file(self, nodes: List[CanonicalNode], out_path: Optional[str] = None) -> str:
        path_str = out_path or settings.exporter.clash_export_path
        path = Path(path_str)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        content = self.clash_exporter.export_full_config(nodes, mixed_port=settings.exporter.mixed_port)
        path.write_text(content, encoding="utf-8")
        return str(path.absolute())

    async def trigger_kernel_reload(self, api_url: str = "http://127.0.0.1:9090/configs?force=true", secret: str = "") -> bool:
        """向本地 Clash / Mihomo / Sing-box 控制端口发送配置热重载指令"""
        headers = {}
        if secret:
            headers["Authorization"] = f"Bearer {secret}"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.put(api_url, headers=headers)
                return resp.status_code in (200, 204)
        except Exception:
            return False


exporter_controller = ExporterController()
