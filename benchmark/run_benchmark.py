"""Сравнение доставки сообщений через WebSocket и через периодический HTTP-опрос.

Сценарий: один отправитель и N получателей находятся в одной комнате.
Отправитель публикует M сообщений с равным интервалом. Для каждого сообщения и
каждого получателя фиксируется задержка доставки — время от отправки до момента,
когда получатель увидел сообщение. Все клиенты работают в одном процессе,
поэтому время измеряется одними часами (time.perf_counter).

Запуск (сервер должен быть запущен на http://localhost:8000):
    python run_benchmark.py --receivers 20 --messages 50
"""
import argparse
import asyncio
import json
import statistics
import time
import uuid

import httpx
import websockets

API = "http://localhost:8000"
WS = "ws://localhost:8000"


async def register(client: httpx.AsyncClient, prefix: str) -> dict:
    name = f"{prefix}_{uuid.uuid4().hex[:8]}"
    r = await client.post("/api/auth/register", json={"username": name, "display_name": name, "password": "bench123"})
    r.raise_for_status()
    data = r.json()
    return {"token": data["access_token"], "headers": {"Authorization": f"Bearer {data['access_token']}"}}


async def prepare(client: httpx.AsyncClient, receivers: int):
    sender = await register(client, "sender")
    users = [await register(client, "recv") for _ in range(receivers)]
    room = (await client.post("/api/rooms", json={"name": f"bench-{uuid.uuid4().hex[:6]}"},
                              headers=sender["headers"])).json()
    await asyncio.gather(*(client.post(f"/api/rooms/{room['id']}/join", headers=u["headers"]) for u in users))
    return sender, users, room["id"]


def http_overhead(response: httpx.Response) -> int:
    """Приблизительный размер стартовых строк и заголовков HTTP-запроса и ответа в байтах."""
    req = response.request
    request_head = len(f"{req.method} {req.url.raw_path.decode()} HTTP/1.1\r\n") + sum(
        len(k) + len(v) + 4 for k, v in req.headers.raw
    )
    response_head = len("HTTP/1.1 200 OK\r\n") + sum(len(k) + len(v) + 4 for k, v in response.headers.raw)
    return request_head + response_head + 4


def summary(latencies_ms: list[float]) -> dict:
    data = sorted(latencies_ms)
    return {
        "count": len(data),
        "mean_ms": round(statistics.mean(data), 2),
        "median_ms": round(statistics.median(data), 2),
        "p95_ms": round(data[int(len(data) * 0.95) - 1], 2),
        "max_ms": round(data[-1], 2),
    }


async def bench_websocket(receivers: int, messages: int, interval: float) -> dict:
    async with httpx.AsyncClient(base_url=API) as client:
        sender, users, room_id = await prepare(client, receivers)
    sent_at: dict[str, float] = {}
    latencies: list[float] = []
    frames = {"count": 0, "bytes": 0}
    done = asyncio.Event()
    expected = messages * receivers

    async def receiver(user):
        async with websockets.connect(f"{WS}/ws/rooms/{room_id}?token={user['token']}") as ws:
            ready.release()
            async for raw in ws:
                now = time.perf_counter()
                event = json.loads(raw)
                if event["type"] == "message" and event["message"]["client_id"] in sent_at:
                    # Учитываются только кадры с сообщениями: служебные события presence не входят в сравнение.
                    frames["count"] += 1
                    frames["bytes"] += len(raw)
                    latencies.append((now - sent_at[event["message"]["client_id"]]) * 1000)
                    if len(latencies) >= expected:
                        done.set()
                if done.is_set():
                    return

    ready = asyncio.Semaphore(0)
    tasks = [asyncio.create_task(receiver(u)) for u in users]
    for _ in users:
        await ready.acquire()
    await asyncio.sleep(0.5)

    started = time.perf_counter()
    async with websockets.connect(f"{WS}/ws/rooms/{room_id}?token={sender['token']}") as ws:
        for i in range(messages):
            client_id = uuid.uuid4().hex
            sent_at[client_id] = time.perf_counter()
            await ws.send(json.dumps({"type": "message", "text": f"benchmark #{i}", "client_id": client_id}))
            await asyncio.sleep(interval)
        await asyncio.wait_for(done.wait(), timeout=30)
    duration = time.perf_counter() - started
    for t in tasks:
        t.cancel()
    return {
        "mode": "WebSocket",
        **summary(latencies),
        "requests": messages,  # одно сообщение отправителя = один кадр, без запросов от получателей
        "frames_to_receivers": frames["count"],
        "bytes_to_receivers": frames["bytes"],
        "empty_responses": 0,
        "duration_s": round(duration, 2),
    }


async def bench_polling(receivers: int, messages: int, interval: float, poll_interval: float) -> dict:
    limits = httpx.Limits(max_connections=receivers + 5)
    async with httpx.AsyncClient(base_url=API, limits=limits, timeout=30) as client:
        sender, users, room_id = await prepare(client, receivers)
        sent_at: dict[str, float] = {}
        latencies: list[float] = []
        stats = {"requests": 0, "empty": 0, "bytes": 0}
        stop = asyncio.Event()

        async def poller(user):
            last_id = 0
            seen = 0
            while not stop.is_set() and seen < messages:
                r = await client.get(f"/api/rooms/{room_id}/messages", params={"after_id": last_id},
                                     headers=user["headers"])
                now = time.perf_counter()
                stats["requests"] += 1
                stats["bytes"] += len(r.content) + http_overhead(r)
                batch = r.json()
                if not batch:
                    stats["empty"] += 1
                for m in batch:
                    last_id = max(last_id, m["id"])
                    if m["client_id"] in sent_at:
                        latencies.append((now - sent_at[m["client_id"]]) * 1000)
                        seen += 1
                await asyncio.sleep(poll_interval)

        tasks = [asyncio.create_task(poller(u)) for u in users]
        await asyncio.sleep(poll_interval)
        started = time.perf_counter()
        for i in range(messages):
            client_id = uuid.uuid4().hex
            sent_at[client_id] = time.perf_counter()
            r = await client.post(f"/api/rooms/{room_id}/messages",
                                  json={"text": f"benchmark #{i}", "client_id": client_id},
                                  headers=sender["headers"])
            r.raise_for_status()
            await asyncio.sleep(interval)
        await asyncio.wait_for(asyncio.gather(*tasks), timeout=60)
        stop.set()
        duration = time.perf_counter() - started
    return {
        "mode": f"HTTP-опрос {int(poll_interval * 1000)} мс",
        **summary(latencies),
        "requests": stats["requests"] + messages,
        "frames_to_receivers": stats["requests"],
        "bytes_to_receivers": stats["bytes"],
        "empty_responses": stats["empty"],
        "duration_s": round(duration, 2),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receivers", type=int, default=20)
    parser.add_argument("--messages", type=int, default=50)
    parser.add_argument("--interval", type=float, default=0.2, help="интервал между сообщениями, с")
    parser.add_argument("--output", default="results.json")
    args = parser.parse_args()

    results = [await bench_websocket(args.receivers, args.messages, args.interval)]
    for poll in (0.5, 1.0, 2.0):
        results.append(await bench_polling(args.receivers, args.messages, args.interval, poll))

    for r in results:
        print(f"{r['mode']:<22} mean={r['mean_ms']:>8} ms  p95={r['p95_ms']:>8} ms  "
              f"requests={r['requests']:>5}  empty={r['empty_responses']:>5}  bytes={r['bytes_to_receivers']}")
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump({"params": vars(args), "results": results}, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    asyncio.run(main())
