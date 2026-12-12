from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routers import auth, rooms, ws
from .ws_manager import manager

app = FastAPI(
    title="WaveChat API",
    description="REST API и WebSocket-канал чат-приложения реального времени",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(rooms.router)
app.include_router(ws.router)


@app.get("/api/health", tags=["service"])
async def health() -> dict:
    return {"status": "ok", "connections": manager.connections_count()}
