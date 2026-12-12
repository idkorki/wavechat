from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import Message, Room, RoomMember, User
from .schemas import MessageDto, RoomDto, UserDto


def to_message_dto(message: Message) -> MessageDto:
    return MessageDto(
        id=message.id,
        room_id=message.room_id,
        author=UserDto.model_validate(message.author),
        text=message.text,
        client_id=message.client_id,
        created_at=message.created_at,
    )


async def get_membership(session: AsyncSession, room_id: int, user_id: int) -> RoomMember | None:
    return await session.scalar(
        select(RoomMember).where(RoomMember.room_id == room_id, RoomMember.user_id == user_id)
    )


async def list_rooms(session: AsyncSession, user: User) -> list[RoomDto]:
    """Список комнат с числом участников, последним сообщением и счётчиком непрочитанных."""
    members_count = (
        select(RoomMember.room_id, func.count().label("cnt")).group_by(RoomMember.room_id).subquery()
    )
    rows = (
        await session.execute(
            select(Room, func.coalesce(members_count.c.cnt, 0), RoomMember)
            .outerjoin(members_count, members_count.c.room_id == Room.id)
            .outerjoin(RoomMember, (RoomMember.room_id == Room.id) & (RoomMember.user_id == user.id))
            .order_by(Room.name)
        )
    ).all()

    last_ids = select(func.max(Message.id)).group_by(Message.room_id)
    last_messages = {
        m.room_id: m
        for m in await session.scalars(
            select(Message).where(Message.id.in_(last_ids)).options(selectinload(Message.author))
        )
    }

    result: list[RoomDto] = []
    for room, count, membership in rows:
        unread = 0
        if membership is not None:
            unread = await session.scalar(
                select(func.count())
                .select_from(Message)
                .where(
                    Message.room_id == room.id,
                    Message.author_id != user.id,
                    Message.id > (membership.last_read_message_id or 0),
                )
            ) or 0
        last = last_messages.get(room.id)
        result.append(
            RoomDto(
                id=room.id,
                name=room.name,
                description=room.description,
                created_at=room.created_at,
                members_count=count,
                is_member=membership is not None,
                unread_count=unread,
                last_message=to_message_dto(last) if last else None,
            )
        )
    return result


async def create_room(session: AsyncSession, user: User, name: str, description: str | None) -> Room | None:
    name = name.strip()
    if await session.scalar(select(Room.id).where(func.lower(Room.name) == name.lower())):
        return None
    room = Room(name=name, description=(description or "").strip() or None, created_by_id=user.id)
    room.members.append(RoomMember(user_id=user.id))
    session.add(room)
    await session.commit()
    return room


async def join_room(session: AsyncSession, room_id: int, user: User) -> bool:
    if await session.get(Room, room_id) is None:
        return False
    if await get_membership(session, room_id, user.id) is None:
        session.add(RoomMember(room_id=room_id, user_id=user.id))
        await session.commit()
    return True


async def get_history(
    session: AsyncSession, room_id: int, before_id: int | None, limit: int
) -> list[MessageDto]:
    """Страница истории: limit сообщений перед before_id в хронологическом порядке.

    Используется пагинация по ключу (keyset): условие id < before_id и индекс
    (room_id, id) позволяют не сканировать пропущенные строки, как при OFFSET.
    """
    query = select(Message).where(Message.room_id == room_id)
    if before_id is not None:
        query = query.where(Message.id < before_id)
    messages = (
        await session.scalars(
            query.order_by(Message.id.desc()).limit(limit).options(selectinload(Message.author))
        )
    ).all()
    return [to_message_dto(m) for m in reversed(messages)]


async def get_messages_after(session: AsyncSession, room_id: int, after_id: int, limit: int) -> list[MessageDto]:
    """Новые сообщения после after_id. Используется клиентом в режиме HTTP-опроса."""
    messages = await session.scalars(
        select(Message)
        .where(Message.room_id == room_id, Message.id > after_id)
        .order_by(Message.id)
        .limit(limit)
        .options(selectinload(Message.author))
    )
    return [to_message_dto(m) for m in messages]


async def save_message(
    session: AsyncSession, room_id: int, author: User, text: str, client_id: str | None
) -> MessageDto:
    message = Message(room_id=room_id, author_id=author.id, text=text.strip(), client_id=client_id)
    session.add(message)
    await session.commit()
    message.author = author
    return to_message_dto(message)


async def mark_read(session: AsyncSession, room_id: int, user_id: int, message_id: int) -> None:
    membership = await get_membership(session, room_id, user_id)
    if membership and (membership.last_read_message_id or 0) < message_id:
        membership.last_read_message_id = message_id
        await session.commit()


async def get_users(session: AsyncSession, ids: list[int]) -> list[UserDto]:
    if not ids:
        return []
    users = await session.scalars(select(User).where(User.id.in_(ids)).order_by(User.display_name))
    return [UserDto.model_validate(u) for u in users]
