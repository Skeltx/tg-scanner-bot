from __future__ import annotations

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Awaitable, Callable

_SEEN_MAX = 4096


@dataclass(frozen=True)
class PendingPhoto:
    message_id: int
    file_id: str


OnReady = Callable[[int, str, list[PendingPhoto]], Awaitable[None]]


@dataclass
class _GroupState:
    items: dict[int, PendingPhoto] = field(default_factory=dict)
    timer: asyncio.Task | None = None


class AlbumCollector:
    """Collects Telegram media-group messages and flushes them after a quiet period."""

    def __init__(self, debounce_seconds: float, max_pages: int, on_ready: OnReady) -> None:
        self._debounce_seconds = debounce_seconds
        self._max_pages = max_pages
        self._on_ready = on_ready
        self._groups: dict[tuple[int, str], _GroupState] = {}
        self._seen: OrderedDict[tuple[int, str, int], None] = OrderedDict()

    def add(self, chat_id: int, media_group_id: str, photo: PendingPhoto) -> bool:
        if (chat_id, media_group_id, photo.message_id) in self._seen:
            return True
        key = (chat_id, media_group_id)
        state = self._groups.get(key)
        if state is None:
            state = _GroupState()
            self._groups[key] = state

        if photo.message_id in state.items:
            return True
        if len(state.items) >= self._max_pages:
            return False

        state.items[photo.message_id] = photo
        if state.timer is not None and not state.timer.done():
            state.timer.cancel()
        state.timer = asyncio.create_task(self._flush_later(key))
        return True

    async def _flush_later(self, key: tuple[int, str]) -> None:
        await asyncio.sleep(self._debounce_seconds)
        state = self._groups.pop(key, None)
        if state is None:
            return
        chat_id, media_group_id = key
        items = sorted(state.items.values(), key=lambda p: p.message_id)
        for item in items:
            seen_key = (chat_id, media_group_id, item.message_id)
            self._seen[seen_key] = None
            self._seen.move_to_end(seen_key)
        while len(self._seen) > _SEEN_MAX:
            self._seen.popitem(last=False)
        await self._on_ready(chat_id, media_group_id, items)

    async def shutdown(self) -> None:
        tasks = [
            state.timer
            for state in self._groups.values()
            if state.timer is not None and not state.timer.done()
        ]
        for task in tasks:
            task.cancel()
        self._groups.clear()
