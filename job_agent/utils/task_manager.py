"""In-memory registry for async background scan tasks."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class TaskEntry:
    task_id: str
    status: str = "pending"  # pending | running | complete | error
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error: str | None = None
    # WebSocket queues: each connected client gets its own queue
    queues: list[asyncio.Queue] = field(default_factory=list)
    result: Any = None


class TaskManager:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskEntry] = {}

    def create(self, task_id: str) -> TaskEntry:
        entry = TaskEntry(task_id=task_id)
        self._tasks[task_id] = entry
        return entry

    def get(self, task_id: str) -> TaskEntry | None:
        return self._tasks.get(task_id)

    def subscribe(self, task_id: str) -> asyncio.Queue:
        """Return a new queue that will receive events for this task."""
        q: asyncio.Queue = asyncio.Queue()
        entry = self._tasks.get(task_id)
        if entry:
            entry.queues.append(q)
        return q

    def unsubscribe(self, task_id: str, queue: asyncio.Queue) -> None:
        entry = self._tasks.get(task_id)
        if entry and queue in entry.queues:
            entry.queues.remove(queue)

    async def emit(self, task_id: str, event: dict) -> None:
        """Broadcast an event to all WebSocket subscribers."""
        entry = self._tasks.get(task_id)
        if entry:
            for q in list(entry.queues):
                await q.put(event)


# Module-level singleton
task_manager = TaskManager()
