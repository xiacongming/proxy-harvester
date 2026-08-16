import asyncio
from pathlib import Path
from typing import Optional, Tuple
import httpx
from src.models.source import HarvestSource, SourceType


class SourceFetcher:
    """异步抓取器：支持 HTTP/HTTPS 订阅拉取、GitHub 镜像容灾回退、本地文件读取与静态文本解析"""

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "ClashforWindows/0.20.39 ClashMeta/1.18.1 v2rayN/6.23 Sing-box/1.9.0 Mozilla/5.0",
            "Accept": "*/*",
        }
        # GitHub raw 加速镜像前缀
        self.github_mirrors = [
            "",  # 原 URL
            "https://raw.gitmirror.com/",
            "https://ghfast.top/",
        ]

    async def _fetch_url(self, client: httpx.AsyncClient, url: str) -> Tuple[bool, str, Optional[str]]:
        try:
            resp = await client.get(url)
            if resp.status_code == 200:
                text = resp.text.strip()
                if text:
                    return True, text, None
                return False, "", "Response content is empty"
            return False, "", f"HTTP status {resp.status_code}"
        except httpx.TimeoutException:
            return False, "", "Connection timeout (20s)"
        except httpx.ConnectError as e:
            return False, "", f"Connect error: {e}"
        except Exception as e:
            return False, "", str(e)

    async def fetch(self, source: HarvestSource) -> Tuple[bool, str, Optional[str]]:
        """
        拉取源数据，带 GitHub 镜像容灾机制
        返回: (is_success, raw_content, error_message)
        """
        if source.source_type in (SourceType.SUBSCRIPTION, SourceType.WEB_PAGE):
            url = source.url_or_path.strip()
            if not url.startswith(("http://", "https://")):
                return False, "", f"Invalid URL format: {url}"

            async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, follow_redirects=True, verify=False) as client:
                # 1. 尝试直接拉取
                ok, content, err = await self._fetch_url(client, url)
                if ok:
                    return True, content, None

                # 2. 如果是 GitHub raw 链接且失败，尝试加速镜像
                if "raw.githubusercontent.com" in url:
                    path_part = url.replace("https://raw.githubusercontent.com/", "")
                    for mirror in self.github_mirrors:
                        if not mirror:
                            continue
                        mirror_url = f"{mirror}{path_part}"
                        m_ok, m_content, m_err = await self._fetch_url(client, mirror_url)
                        if m_ok:
                            return True, m_content, None

                return False, "", err or "Failed to fetch URL"

        elif source.source_type == SourceType.LOCAL_FILE:
            file_path = Path(source.url_or_path.strip())
            if not file_path.exists():
                return False, "", f"Local file not found: {file_path}"
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                return True, content, None
            except Exception as e:
                return False, "", str(e)

        elif source.source_type == SourceType.STATIC_TEXT:
            return True, source.url_or_path, None

        return False, "", f"Unsupported source type: {source.source_type}"
