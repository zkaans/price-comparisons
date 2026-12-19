"""Vercel Python ASGI entrypoint wrapping backend.main:app under /api."""

import json
import os
from queue import Queue

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("REPOSITORY_MODE", "mock")
os.environ.setdefault("ENABLE_TCP_SERVER", "false")
os.environ.setdefault("MOCK_PASSWORD", "DemoPass123!")
os.environ.setdefault("JWT_SECRET_KEY", "pricewise-vercel-fallback-secret-key-2026")

_origins = ["http://localhost:5173"]
for _env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
    _host = os.getenv(_env_key, "").strip()
    if _host:
        _origin = _host if _host.startswith(("http://", "https://")) else f"https://{_host}"
        if _origin not in _origins:
            _origins.append(_origin)
if not os.getenv("ALLOWED_ORIGINS"):
    os.environ["ALLOWED_ORIGINS"] = json.dumps(_origins)

from backend.core.meta import registry
from backend.main import app as _fastapi_app, build_repository
from backend.sockets.hub import WebSocketManager
from backend.sockets.workers import Counter


def _ensure_initialized() -> None:
    # shortcut: serverless cold-start fallback if adapter skips ASGI lifespan
    state = _fastapi_app.state
    if getattr(state, "running", False):
        return
    cfg = state.settings
    state.repo = build_repository(cfg)
    state.services = {name: cls(state.repo, cfg) for name, cls in registry.items()}
    state.events = Queue(maxsize=512)
    state.counter = Counter()
    state.hub = WebSocketManager()
    state.workers = []
    state.tcp = None
    state.running = True


class StripApiPrefixMiddleware:
    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            _ensure_initialized()
            path = scope.get("path", "")
            if path == "/api":
                scope = dict(scope, path="/")
            elif path.startswith("/api/"):
                scope = dict(scope, path=path[4:])
        await self.asgi_app(scope, receive, send)


# Wrap at ASGI level so both HTTP and WebSocket routes strip /api
app = StripApiPrefixMiddleware(_fastapi_app)
