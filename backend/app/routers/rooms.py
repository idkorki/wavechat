from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from .. import chat_service as chat
from ..config import get_settings
from ..db import get_session
from ..models import Room, User
from ..schemas import CreateRoomDto, MessageDto, ReadDto, RoomDto, SendMessageDto, UserDto
from ..security import get_current_user
from ..ws_manager import manager

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


async def require_member(session: AsyncSession, room_id: int, user: User) -> None:
    if await session.get(Room, room_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Room not found")
    if await chat.get_membership(session, room_id, user.id) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join the room first")


@router.get("", response_model=list[RoomDto])
async def list_rooms(user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    return await chat.list_rooms(session, user)


@router.post("", response_model=RoomDto, status_code=status.HTTP_201_CREATED)
async def create_room(
    dto: CreateRoomDto, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
):
    room = await chat.create_room(session, user, dto.name, dto.description)
    if room is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Room with this name already exists")
    return RoomDto(
        id=room.id, name=room.name, description=room.description, created_at=room.created_at,
        members_count=1, is_member=True,
    )


@router.post("/{room_id}/join", status_code=status.HTTP_204_NO_CONTENT)
async def join_room(room_id: int, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    if not await chat.join_room(session, room_id, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Room not found")


@router.get("/{room_id}/messages", response_model=list[MessageDto])
async def get_messages(
    room_id: int,
    before_id: int | None = Query(default=None, ge=1),
    after_id: int | None = Query(default=None, ge=0),
    limit: int = Query(default=None, ge=1, le=200),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """История сообщений комнаты.

    before_id — страница более старых сообщений (подгрузка истории при прокрутке);
    after_id — новые сообщения, появившиеся после указанного (режим HTTP-опроса).
    """
    await require_member(session, room_id, user)
    limit = limit or get_settings().history_page_size
    if after_id is not None:
        return await chat.get_messages_after(session, room_id, after_id, limit)
    return await chat.get_history(session, room_id, before_id, limit)


@router.post("/{room_id}/messages", response_model=MessageDto, status_code=status.HTTP_201_CREATED)
async def send_message(
    room_id: int,
    dto: SendMessageDto,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Отправка сообщения по HTTP. Сообщение также рассылается WebSocket-клиентам комнаты."""
    await require_member(session, room_id, user)
    if not dto.text.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Message is empty")
    message = await chat.save_message(session, room_id, user, dto.text, dto.client_id)
    await manager.broadcast(room_id, {"type": "message", "message": message.model_dump(mode="json")})
    return message


@router.post("/{room_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    room_id: int, dto: ReadDto, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
):
    await require_member(session, room_id, user)
    await chat.mark_read(session, room_id, user.id, dto.message_id)


@router.get("/{room_id}/online", response_model=list[UserDto])
async def online_users(
    room_id: int, user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
):
    await require_member(session, room_id, user)
    return await chat.get_users(session, manager.online_user_ids(room_id))
