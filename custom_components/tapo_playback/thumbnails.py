"""Small, in-memory cache for Tapo recording previews. No media file I/O."""
import asyncio
from collections import OrderedDict
from contextlib import aclosing
from time import monotonic

MAX_ITEMS = 96
MAX_IMAGE = 512 * 1024
MAX_BYTES = 8 * 1024 * 1024


class ThumbnailCache:
    def __init__(self):
        self.items = OrderedDict()
        self.size = 0

    def clear(self):
        self.items.clear()
        self.size = 0

    def _remove(self, key):
        _, jpeg = self.items.pop(key)
        self.size -= len(jpeg)

    def get(self, key):
        now = monotonic()
        for old, (expires, _) in list(self.items.items()):
            if now >= expires:
                self._remove(old)
        if key not in self.items:
            return None
        self.items.move_to_end(key)
        return self.items[key][1]

    def put(self, key, jpeg):
        if len(jpeg) > MAX_IMAGE:
            return
        if key in self.items:
            self._remove(key)
        # An empty entry denotes a missing image, not a transient camera error.
        self.items[key] = (monotonic() + (300 if jpeg else 30), jpeg)
        self.size += len(jpeg)
        while len(self.items) > MAX_ITEMS or self.size > MAX_BYTES:
            self._remove(next(iter(self.items)))


async def event_time(hass, controller, start, end):
    # The first detection may follow a pre-recording interval. Use camera time,
    # never the timezone-corrected timestamps displayed by the card.
    result = await hass.async_add_executor_job(
        controller.executeFunction, "searchDetectionList",
        {"playback": {"search_detection_list": {
            "start_index": 0, "end_index": 999, "channel": 0,
            "start_time": start, "end_time": end,
        }}},
    )
    events = result["playback"]["search_detection_list"] or []
    times = (int(event["start_time"]) for event in events)
    return min((t for t in times if start <= t < end), default=None)


async def fetch_thumbnail(hass, controller, start, end):
    from pytapo.media_stream.snapshot import getRecordingSnapshots

    try:
        timestamp = await event_time(hass, controller, start, end)
    except (KeyError, AttributeError, NotImplementedError):
        # Firmware without a detection index may accept the clip start directly.
        timestamp = start
    except Exception as exc:
        if "-71105" in str(exc):
            return b""
        timestamp = start
    if timestamp is None:
        return b""
    async with aclosing(getRecordingSnapshots(controller, [timestamp], timeout=4)) as images:
        jpeg = await anext(images, None)
    if not jpeg or len(jpeg) > MAX_IMAGE or not jpeg.startswith(b"\xff\xd8"):
        return b""
    return bytes(jpeg)


class Previews:
    """Serialize camera work and let list/video requests preempt a preview."""

    def __init__(self):
        self.cache = ThumbnailCache()
        self.pending = {}

    def cancel(self, key):
        task = self.pending.get(key)
        if task is not None:
            task.cancel()

    def clear(self):
        for task in self.pending.values():
            task.cancel()
        self.cache.clear()

    async def get(self, hass, controller, lock, key, start, end):
        cache_key = (key, start, end)
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached
        if lock.locked() or key in self.pending:
            return None

        async def run():
            async with lock, asyncio.timeout(8):
                return await fetch_thumbnail(hass, controller, start, end)

        task = self.pending[key] = asyncio.create_task(run())
        try:
            jpeg = await task
            self.cache.put(cache_key, jpeg)
            return jpeg
        except asyncio.CancelledError:
            if asyncio.current_task().cancelling():
                raise
            return None
        finally:
            self.pending.pop(key, None)
