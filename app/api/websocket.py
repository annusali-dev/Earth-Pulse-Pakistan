"""WebSocket endpoint /ws/live and the Redis subscriber that feeds it."""
import asyncio
import json
import logging

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config.settings import settings
from app.messaging.publishers import REDIS_CHANNELS, SYSTEM_CHANNEL
from app.monitoring import metrics

log = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)
        metrics.WEBSOCKET_CONNECTIONS.set(len(self.clients))

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)
        metrics.WEBSOCKET_CONNECTIONS.set(len(self.clients))

    async def broadcast(self, text: str) -> None:
        for ws in list(self.clients):
            try:
                await ws.send_text(text)
                metrics.WEBSOCKET_MESSAGES.inc()
            except Exception:  # one dead client must not affect the others
                self.disconnect(ws)


manager = ConnectionManager()


async def redis_listener() -> None:
    """Forwards every Redis message to all WebSocket clients. Reconnects forever."""
    channels = [*REDIS_CHANNELS.values(), SYSTEM_CHANNEL]
    while True:
        client = aioredis.Redis(host=settings.redis_host, port=settings.redis_port, decode_responses=True,
                                health_check_interval=15)
        try:
            pubsub = client.pubsub()
            await pubsub.subscribe(*channels)
            log.info("Redis subscriber connected")
            async for message in pubsub.listen():
                if message["type"] == "message":
                    await manager.broadcast(json.dumps({"channel": message["channel"],
                                                        "event": json.loads(message["data"])}))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("Redis subscriber lost (%s), retrying in 3s", type(exc).__name__)
            await manager.broadcast(json.dumps({"channel": SYSTEM_CHANNEL, "event": {"event": "redis_down"}}))
            await asyncio.sleep(3)
        finally:
            try:
                await client.aclose()
            except Exception:
                pass


@router.websocket("/ws/live")
async def live(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        await ws.send_text(json.dumps({"channel": SYSTEM_CHANNEL, "event": {"event": "connected"}}))
        while True:
            await ws.receive_text()  # we only listen; this notices when the client leaves
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(ws)
