import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from .. import chat_service as chat
from ..db import SessionFactory
from ..models import Room, User
from ..schemas import SendMessageDto, UserDto
from ..security import decode_token
from ..ws_manager import manager

router = APIRouter()

# Коды закрытия соединения из диапазона 4000–4999, зарезервированного для приложений.
CLOSE_UNAUTHORIZED = 4401
CLOSE_FORBIDDEN = 4403


@router.websocket("/ws/rooms/{room_id}")
async def room_socket(websocket: WebSocket, room_id: int, token: str = "") -> None:
    """Канал комнаты: приём сообщений от клиента и рассылка событий участникам.

    Браузерный WebSocket не позволяет передать заголовок Authorization,
    поэтому JWT передаётся в параметре token строки подключения.
    """
    user_id = decode_token(token)
    async with SessionFactory() as session:
        user = await session.get(User, user_id) if user_id else None
        if user is None:
            await websocket.close(code=CLOSE_UNAUTHORIZED)
            return
        if await session.get(Room, room_id) is None or await chat.get_membership(session, room_id, user.id) is None:
            await websocket.close(code=CLOSE_FORBIDDEN)
            return
        author = UserDto.model_validate(user)

    await websocket.accept()
    if await manager.connect(room_id, user.id, websocket):
        await broadcast_presence(room_id)
    else:
        await send_presence(websocket, room_id)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "detail": "Invalid JSON"})
                continue
            await handle_event(websocket, room_id, user, author, data)
    except WebSocketDisconnect:
        pass
    finally:
        if await manager.disconnect(room_id, user.id, websocket):
            await broadcast_presence(room_id)


async def handle_event(websocket: WebSocket, room_id: int, user: User, author: UserDto, data: dict) -> None:
    event_type = data.get("type")
    if event_type == "message":
        try:
            dto = SendMessageDto.model_validate(data)
        except ValidationError:
            await websocket.send_json({"type": "error", "detail": "Message must contain 1-2000 characters"})
            return
        if not dto.text.strip():
            await websocket.send_json({"type": "error", "detail": "Message is empty"})
            return
        async with SessionFactory() as session:
            message = await chat.save_message(session, room_id, user, dto.text, dto.client_id)
        await manager.broadcast(room_id, {"type": "message", "message": message.model_dump(mode="json")})
    elif event_type == "typing":
        await manager.broadcast(room_id, {"type": "typing", "user": author.model_dump()}, exclude=websocket)
    elif event_type == "read" and isinstance(data.get("message_id"), int):
        async with SessionFactory() as session:
            await chat.mark_read(session, room_id, user.id, data["message_id"])
    elif event_type == "ping":
        await websocket.send_json({"type": "pong"})
    else:
        await websocket.send_json({"type": "error", "detail": f"Unknown event type: {event_type}"})


async def online_payload(room_id: int) -> dict:
    async with SessionFactory() as session:
        users = await chat.get_users(session, manager.online_user_ids(room_id))
    return {"type": "presence", "online": [u.model_dump() for u in users]}


async def broadcast_presence(room_id: int) -> None:
    await manager.broadcast(room_id, await online_payload(room_id))


async def send_presence(websocket: WebSocket, room_id: int) -> None:
    await websocket.send_json(await online_payload(room_id))
