import asyncio

from bot.grouping import AlbumCollector, PendingPhoto


def run(coro):
    return asyncio.run(coro)


def test_flushes_after_debounce_sorted_by_message_id():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append((chat_id, group_id, [p.message_id for p in items]))

        collector = AlbumCollector(0.05, 20, on_ready)
        for mid in (3, 1, 2):
            assert collector.add(10, "g1", PendingPhoto(mid, f"f{mid}")) is True
        await asyncio.sleep(0.15)
        await collector.shutdown()
        return flushed

    assert run(scenario()) == [(10, "g1", [1, 2, 3])]


def test_new_photo_extends_debounce():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append(len(items))

        collector = AlbumCollector(0.1, 20, on_ready)
        collector.add(1, "g", PendingPhoto(1, "a"))
        await asyncio.sleep(0.06)
        collector.add(1, "g", PendingPhoto(2, "b"))
        await asyncio.sleep(0.06)
        mid_flush = list(flushed)
        await asyncio.sleep(0.1)
        await collector.shutdown()
        return mid_flush, flushed

    mid_flush, flushed = run(scenario())
    assert mid_flush == []
    assert flushed == [2]


def test_rejects_items_over_max_pages():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append([p.message_id for p in items])

        collector = AlbumCollector(0.05, 2, on_ready)
        assert collector.add(1, "g", PendingPhoto(1, "a")) is True
        assert collector.add(1, "g", PendingPhoto(2, "b")) is True
        assert collector.add(1, "g", PendingPhoto(3, "c")) is False
        await asyncio.sleep(0.12)
        await collector.shutdown()
        return flushed

    assert run(scenario()) == [[1, 2]]


def test_duplicate_message_id_is_ignored():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append([p.message_id for p in items])

        collector = AlbumCollector(0.05, 20, on_ready)
        assert collector.add(1, "g", PendingPhoto(1, "a")) is True
        assert collector.add(1, "g", PendingPhoto(1, "a")) is True
        await asyncio.sleep(0.12)
        await collector.shutdown()
        return flushed

    assert run(scenario()) == [[1]]


def test_duplicate_after_flush_is_ignored():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append([p.message_id for p in items])

        collector = AlbumCollector(0.05, 20, on_ready)
        collector.add(1, "g", PendingPhoto(5, "a"))
        await asyncio.sleep(0.12)
        assert collector.add(1, "g", PendingPhoto(5, "a")) is True
        await asyncio.sleep(0.12)
        await collector.shutdown()
        return flushed

    assert run(scenario()) == [[5]]


def test_groups_and_chats_are_independent():
    async def scenario():
        flushed = []

        async def on_ready(chat_id, group_id, items):
            flushed.append((chat_id, group_id, [p.message_id for p in items]))

        collector = AlbumCollector(0.05, 20, on_ready)
        collector.add(1, "g1", PendingPhoto(1, "a"))
        collector.add(2, "g2", PendingPhoto(7, "b"))
        await asyncio.sleep(0.12)
        await collector.shutdown()
        return sorted(flushed)

    assert run(scenario()) == [(1, "g1", [1]), (2, "g2", [7])]
