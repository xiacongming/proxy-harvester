import atexit
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from src.config import settings
from src.core.runner import core_runner
from src.system.proxy_win import WindowsSystemProxy
from .routes import router

# 进程退出时兜底关闭系统代理
atexit.register(WindowsSystemProxy.disable_proxy)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时：检查若未运行内核，强制清理遗留的 Windows 代理，确保用户网络正常
    if not core_runner.current_process or core_runner.current_process.poll() is not None:
        WindowsSystemProxy.disable_proxy()
    yield
    # 服务关闭时：断开内核并彻底还原系统代理
    await core_runner.disconnect()
    WindowsSystemProxy.disable_proxy()


def create_app() -> FastAPI:
    app = FastAPI(
        title="ProxyHarvester API",
        description="代理节点聚合、测速、标准化与内核联动系统",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    # 静态前端管理页面挂载
    static_dir = Path(__file__).parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)

    @app.get("/", include_in_schema=False)
    async def serve_ui():
        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return {"message": "ProxyHarvester API is running. Static UI not built."}

    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    return app


app = create_app()
