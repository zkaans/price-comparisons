"""ASGI entry point. Run one process per listener."""

import asyncio
import hmac
import os
from contextlib import asynccontextmanager
from queue import Queue
from secrets import token_bytes

from fastapi import Depends, FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import PositiveInt, SecretStr

from backend.config import Settings
from backend.core.dependencies import require_admin
from backend.core.errors import Problem
from backend.core.meta import registry
from backend.repositories.adapter import RealRepositoryAdapter
from backend.repositories.mock import MockRepository
from backend.routers import catalog, private
from backend.schemas import Error, Event, Update
from backend.sockets.hub import WebSocketManager
from backend.sockets.tcp import TCPServer
from backend.sockets.workers import AlertWorker, Counter


def build_repository(settings: Settings):
    if settings.repository_mode == "mysql":
        return RealRepositoryAdapter()
    return MockRepository(settings.mock_password.get_secret_value())


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = app.state
    if getattr(state, "running", False):
        raise RuntimeError("Already running")
    cfg = state.settings
    # Mock IDs are reused after restart. Invalidate tokens from the previous store.
    if cfg.repository_mode == "mock" and not os.getenv("VERCEL"):
        derived = hmac.digest(
            cfg.jwt_secret_key.get_secret_value().encode(), token_bytes(32), "sha256"
        ).hex()
        cfg = cfg.model_copy(update={"jwt_secret_key": SecretStr(derived)})
        state.settings = cfg
    state.repo = await asyncio.to_thread(build_repository, cfg)
    state.services = {name: cls(state.repo, cfg) for name, cls in registry.items()}
    state.events = Queue(maxsize=512)
    state.counter = Counter()
    state.hub = WebSocketManager()
    state.workers = [
        AlertWorker(
            state.events, state.services["notifications"], state.hub, state.counter
        )
        for _ in range(cfg.alert_worker_count)
    ]
    state.tcp = TCPServer(cfg, state.events) if cfg.enable_tcp_server else None
    state.running = True
    try:
        for worker in state.workers:
            worker.start()
        if state.tcp:
            state.tcp.start()
        yield
    finally:

        def drain():
            if state.tcp and state.tcp.ident is not None:
                state.tcp.stop()
            state.events.join()
            for worker in state.workers:
                if worker.is_alive():
                    state.events.put(None)
            for worker in state.workers:
                if worker.ident is not None:
                    worker.join()

        await asyncio.to_thread(drain)
        state.running = False


errors = {
    code: {"model": Error, "description": msg}
    for code, msg in {
        400: "Inconsistent filters",
        401: "Invalid credentials or token",
        403: "Admin only",
        404: "Missing or private resource",
        409: "Conflict",
        422: "Invalid input",
        500: "Unexpected failure",
        503: "Repository unavailable",
    }.items()
}


def create_app(cfg: Settings) -> FastAPI:
    app = FastAPI(title=cfg.app_name, lifespan=lifespan, responses=errors)
    app.state.settings = cfg
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    app.include_router(catalog.router)
    app.include_router(private.router)

    @app.exception_handler(Problem)
    async def problem(request: Request, exc: Problem):
        return JSONResponse(
            {"detail": exc.detail},
            exc.status,
            headers={"WWW-Authenticate": "Bearer"} if exc.status == 401 else {},
        )

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError):
        return JSONResponse(
            {"detail": "Invalid request. Check the documented fields and limits."}, 422
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        return JSONResponse({"detail": "Internal server error"}, 500)

    @app.get("/", tags=["System"])
    def root() -> dict[str, str]:
        """Locate interactive documentation."""
        return {"name": cfg.app_name, "docs": "/docs"}

    @app.get("/health", tags=["System"])
    def health() -> dict:
        """Check repository access and inspect background activity."""
        state = app.state
        state.repo.get_categories()
        return {
            "status": "ok",
            "mode": cfg.repository_mode,
            "workers": sum(w.is_alive() for w in state.workers),
            "processed": state.counter.value,
            "services": sorted(state.services),
        }

    @app.websocket("/ws/alerts")
    async def live(ws: WebSocket):
        await app.state.hub.connect(ws)

    @app.patch(
        "/admin/listings/{listing_id}",
        tags=["Admin"],
        dependencies=[Depends(require_admin)],
    )
    def admin_update_listing(listing_id: PositiveInt, body: Update) -> Event:
        """Update a listing price (mock or MySQL) and queue live alert processing."""
        event = Event.model_validate(
            app.state.repo.update_listing_price(listing_id, body.new_price)
        )
        if not app.state.workers or os.getenv("VERCEL"):
            app.state.services["notifications"].claim(event.product_id)
        else:
            try:
                app.state.events.put_nowait(event)
            except Exception:
                pass
        return event

    if cfg.repository_mode == "mock":

        @app.patch(
            "/dev/listings/{listing_id}",
            tags=["Development"],
            dependencies=[Depends(require_admin)],
        )
        def simulate(listing_id: PositiveInt, body: Update) -> Event:
            """Commit a mock change. Send the returned event separately over TCP."""
            return app.state.repo.simulate(listing_id, body.new_price)

    return app


app = create_app(Settings())
