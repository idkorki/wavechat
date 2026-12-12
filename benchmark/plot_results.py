"""Строит диаграммы по файлу results.json, полученному run_benchmark.py."""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "results.json"
prefix = sys.argv[2] if len(sys.argv) > 2 else ""
data = json.load(open(path, encoding="utf-8"))["results"]
labels = [r["mode"].replace("HTTP-опрос ", "Опрос\n") for r in data]
colors = ["#2563eb", "#f59e0b", "#f97316", "#dc2626"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})

fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
x = range(len(data))
ax.bar([i - 0.2 for i in x], [r["mean_ms"] for r in data], width=0.4, color=colors, label="Средняя")
ax.bar([i + 0.2 for i in x], [r["p95_ms"] for r in data], width=0.4, color=colors, alpha=0.45, label="95-й перцентиль")
for i, r in enumerate(data):
    ax.text(i - 0.2, r["mean_ms"], f"{r['mean_ms']:.0f}" if r["mean_ms"] >= 10 else f"{r['mean_ms']:.1f}",
            ha="center", va="bottom", fontsize=9)
ax.set_xticks(list(x), labels)
ax.set_ylabel("Задержка доставки, мс")
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(f"{prefix}latency.png")

fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
useful = [r["requests"] - r["empty_responses"] for r in data]
empty = [r["empty_responses"] for r in data]
ax.bar(x, useful, color="#2563eb", label="Запросы/кадры с данными")
ax.bar(x, empty, bottom=useful, color="#cbd5e1", label="Пустые ответы опроса")
for i, r in enumerate(data):
    ax.text(i, r["requests"], str(r["requests"]), ha="center", va="bottom", fontsize=9)
ax.set_xticks(list(x), labels)
ax.set_ylabel("Число HTTP-запросов / отправок")
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", alpha=0.3)
fig.tight_layout()
fig.savefig(f"{prefix}requests.png")
print(f"Сохранены {prefix}latency.png и {prefix}requests.png")
