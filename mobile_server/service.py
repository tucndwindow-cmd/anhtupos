from __future__ import annotations

import socket
import threading
from dataclasses import dataclass
from typing import Optional

import uvicorn

from mobile_server.security import load_config


def local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return str(sock.getsockname()[0])
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


@dataclass(frozen=True)
class MobileConnectionInfo:
    enabled: bool
    ip: str
    port: int
    token: str

    @property
    def base_url(self) -> str:
        return f"http://{self.ip}:{self.port}"


def connection_info() -> MobileConnectionInfo:
    cfg = load_config()
    return MobileConnectionInfo(
        enabled=bool(cfg.get("enabled", True)),
        ip=local_ip(),
        port=int(cfg.get("port", 8765)),
        token=str(cfg.get("api_token", "")),
    )


class MobileServerService:
    """Run Uvicorn in a daemon thread without blocking the PySide6 UI."""

    def __init__(self) -> None:
        self._thread: Optional[threading.Thread] = None
        self._server: Optional[uvicorn.Server] = None
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> bool:
        with self._lock:
            if self.running:
                return True
            cfg = load_config()
            if not cfg.get("enabled", True):
                return False
            uv_config = uvicorn.Config(
                "mobile_server.app:app",
                host=str(cfg.get("host", "0.0.0.0")),
                port=int(cfg.get("port", 8765)),
                log_level="warning",
                reload=False,
                access_log=False,
            )
            self._server = uvicorn.Server(uv_config)
            self._thread = threading.Thread(
                target=self._server.run,
                name="ANTU-Mobile-API",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self) -> None:
        with self._lock:
            if self._server is not None:
                self._server.should_exit = True


mobile_server_service = MobileServerService()
