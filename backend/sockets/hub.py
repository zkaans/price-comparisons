"""All registry changes and WebSocket writes run on the ASGI loop."""

import asyncio
import time
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect

from backend.core.errors import Problem
from backend.core.meta import timed


class WebSocketManager:
    def __init__(self):
        self.clients = defaultdict(dict)

    def discard(self, uid: int, ws: WebSocket):
        group = self.clients.get(uid)
        if group is not None:
            group.pop(ws, None)
            if not group:
                self.clients.pop(uid, None)

    async def connect(self, ws: WebSocket):
        state = ws.app.state
        if ws.headers.get("origin") not in state.settings.allowed_origins:
            await ws.close(code=1008)
            return
        await ws.accept()
        uid = None
        try:
            token = await asyncio.wait_for(ws.receive_text(), 5)
            if len(token) > 4096:
                raise ValueError
            user, expiry = await asyncio.to_thread(
                state.services["auth"].identify, token
            )
            uid = user.id
            lock = asyncio.Lock()
            async with lock:
                self.clients[uid][ws] = (expiry, lock)
                await ws.send_json({"type": "ready"})
            async with asyncio.timeout(max(0, expiry - time.time())):
                while True:
                    await ws.receive_text()
        except WebSocketDisconnect:
            pass
        except (TimeoutError, Problem, ValueError, KeyError, RuntimeError, OSError):
            try:
                await ws.close(code=1008)
            except (RuntimeError, OSError):
                pass
        finally:
            if uid is not None:
                self.discard(uid, ws)

    @timed
    async def send(self, uid: int, payload: dict):
        async def deliver(ws, expiry, lock):
            try:
                async with lock:
                    if expiry > time.time():
                        await asyncio.wait_for(ws.send_json(payload), 2)
            except Exception:
                self.discard(uid, ws)
                try:
                    await asyncio.wait_for(ws.close(code=1011), 1)
                except Exception:
                    pass

        await asyncio.gather(
            *(
                deliver(ws, *info)
                for ws, info in list(self.clients.get(uid, {}).items())
            )
        )
