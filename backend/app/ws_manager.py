import asyncio
import json
from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Хранит активные WebSocket-подключения и рассылает события участникам комнат.

    Один пользователь может открыть чат в нескольких вкладках, поэтому для каждой
    комнаты хранится словарь «пользователь -> множество его подключений».
    Состояние находится в памяти процесса: приложение запускается одним экземпляром.
    """

    def __init__(self) -> None:
        self._rooms: dict[int, dict[int, set[WebSocket]]] = defaultdict(lambda: defaultdict(set))
        self._lock = asyncio.Lock()

    async def connect(self, room_id: int, user_id: int, websocket: WebSocket) -> bool:
        """Регистрирует подключение. Возвращает True, если пользователь только что появился в сети."""
        async with self._lock:
            sockets = self._rooms[room_id][user_id]
            first = not sockets
            sockets.add(websocket)
            return first

    async def disconnect(self, room_id: int, user_id: int, websocket: WebSocket) -> bool:
        """Удаляет подключение. Возвращает True, если у пользователя не осталось открытых вкладок."""
        async with self._lock:
            room = self._rooms.get(room_id)
            if room is None or user_id not in room:
                return False
            room[user_id].discard(websocket)
            if room[user_id]:
                return False
            del room[user_id]
            if not room:
                del self._rooms[room_id]
            return True

    def online_user_ids(self, room_id: int) -> list[int]:
        return sorted(self._rooms.get(room_id, {}).keys())

    def connections_count(self) -> int:
        return sum(len(s) for room in self._rooms.values() for s in room.values())

    async def broadcast(self, room_id: int, event: dict[str, Any], exclude: WebSocket | None = None) -> None:
        """Отправляет событие всем подключениям комнаты.

        JSON сериализуется один раз, а отправка выполняется конкурентно через
        asyncio.gather: медленный клиент не задерживает доставку остальным.
        """
        payload = json.dumps(event, default=str, ensure_ascii=False)
        targets = [
            (user_id, ws)
            for user_id, sockets in list(self._rooms.get(room_id, {}).items())
            for ws in list(sockets)
            if ws is not exclude
        ]
        results = await asyncio.gather(*(ws.send_text(payload) for _, ws in targets), return_exceptions=True)
        for (user_id, ws), result in zip(targets, results):
            if isinstance(result, Exception):
                await self.disconnect(room_id, user_id, ws)


manager = ConnectionManager()
