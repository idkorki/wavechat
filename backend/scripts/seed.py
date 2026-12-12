"""Заполняет базу демонстрационными пользователями, комнатами и сообщениями.

Запуск из каталога backend:  python -m scripts.seed
Пароль всех демонстрационных пользователей: demo123
"""
import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionFactory
from app.models import Message, Room, RoomMember, User
from app.security import hash_password

USERS = [
    ("alex", "Александр Новиков"),
    ("maria", "Мария Соколова"),
    ("dmitry", "Дмитрий Орлов"),
    ("elena", "Елена Белова"),
]

ROOMS = [
    ("общий", "Общие вопросы группы", ["alex", "maria", "dmitry", "elena"]),
    ("курсовая-трпо", "Обсуждение курсовых работ", ["alex", "maria", "dmitry"]),
    ("frontend", "React, TypeScript и вёрстка", ["maria", "elena"]),
]

HISTORY = {
    "курсовая-трпо": [
        ("maria", "Всем привет! Кто уже определился с темой курсовой?", -1500),
        ("dmitry", "Я делаю систему учёта заявок, пока на этапе проектирования БД", -1440),
        ("alex", "У меня чат реального времени на WebSocket и FastAPI", -1380),
        ("alex", "Сейчас как раз сравниваю его с вариантом на HTTP-опросе", -1379),
        ("maria", "Интересно! А какая разница в задержке получилась?", -1300),
        ("alex", "При опросе раз в секунду — в среднем около полсекунды, на WebSocket — единицы миллисекунд", -1250),
        ("dmitry", "Ничего себе, на два порядка", -1200),
        ("maria", "Скинь потом график, хочу вставить пример в свою презентацию", -60),
    ],
    "общий": [
        ("elena", "Напоминаю: защита курсовых 21 декабря", -3000),
        ("dmitry", "Спасибо! Отчёт нужно сдать заранее?", -2950),
        ("elena", "Да, за несколько дней до защиты отправить руководителю", -2900),
    ],
    "frontend": [
        ("maria", "Кто-нибудь пробовал React 19 с новыми хуками?", -800),
        ("elena", "Да, перевела pet-проект, полёт нормальный", -760),
    ],
}


async def main() -> None:
    now = datetime.now(timezone.utc)
    async with SessionFactory() as session:
        users: dict[str, User] = {}
        for username, display_name in USERS:
            user = await session.scalar(select(User).where(User.username == username))
            if user is None:
                user = User(username=username, display_name=display_name, password_hash=hash_password("demo123"))
                session.add(user)
            users[username] = user
        await session.flush()

        for name, description, members in ROOMS:
            if await session.scalar(select(Room.id).where(Room.name == name)):
                continue
            room = Room(name=name, description=description, created_by_id=users[members[0]].id,
                        created_at=now - timedelta(days=2))
            room.members = [RoomMember(user_id=users[m].id) for m in members]
            session.add(room)
            await session.flush()
            for author, text, minutes in HISTORY.get(name, []):
                session.add(Message(room_id=room.id, author_id=users[author].id, text=text,
                                    created_at=now + timedelta(minutes=minutes)))
        await session.commit()
    print("Демонстрационные данные добавлены. Пароль пользователей: demo123")


if __name__ == "__main__":
    asyncio.run(main())
