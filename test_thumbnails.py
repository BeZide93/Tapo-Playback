"""Camera-free tests for preview lookup, cancellation and memory bounds."""
import asyncio
import importlib.util
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

spec = importlib.util.spec_from_file_location(
    "thumbnails", Path(__file__).parent / "custom_components/tapo_playback/thumbnails.py"
)
thumbs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(thumbs)


class PreviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_event_in_clip(self):
        hass = AsyncMock()
        hass.async_add_executor_job.return_value = {"playback": {"search_detection_list": [
            {"start_time": str(t)} for t in (9, 20, 17, 15)
        ]}}
        self.assertEqual(await thumbs.event_time(hass, AsyncMock(), 10, 20), 15)
        self.assertIsNone(await thumbs.event_time(hass, AsyncMock(), 18, 20))

    async def test_snapshot_request_and_cleanup(self):
        requests = []
        closed = []

        async def pictures(controller, timestamps, timeout):
            requests.append(timestamps)
            try:
                yield b"\xff\xd8example"
            finally:
                closed.append(True)

        module = SimpleNamespace(getRecordingSnapshots=pictures)
        with patch.dict("sys.modules", {"pytapo.media_stream.snapshot": module}), \
                patch.object(thumbs, "event_time", side_effect=[None, 42]):
            self.assertEqual(await thumbs.fetch_thumbnail(None, None, 10, 20), b"")
            self.assertEqual(await thumbs.fetch_thumbnail(None, None, 30, 60), b"\xff\xd8example")
            self.assertEqual(requests, [[42]])
            self.assertEqual(closed, [True])

    def test_expiry_and_limits(self):
        cache = thumbs.ThumbnailCache()
        with patch.object(thumbs, "monotonic", return_value=0):
            cache.put(1, b"")
            cache.put(2, b"image")
        with patch.object(thumbs, "monotonic", return_value=31):
            self.assertIsNone(cache.get(1))
            self.assertEqual(cache.get(2), b"image")
        with patch.object(thumbs, "monotonic", return_value=301):
            self.assertIsNone(cache.get(2))
        for i in range(150):
            cache.put(i, b"a")
        self.assertEqual(len(cache.items), thumbs.MAX_ITEMS)
        for i in range(24):
            cache.put(i, bytes(thumbs.MAX_IMAGE))
        self.assertLessEqual(cache.size, thumbs.MAX_BYTES)
        cache.clear()
        self.assertEqual(cache.size, 0)

    async def test_cache_isolation(self):
        previews = thumbs.Previews()
        lock = asyncio.Lock()
        with patch.object(thumbs, "fetch_thumbnail", side_effect=[b"x", b"y"]) as fetch:
            for camera, expected in (("a", b"x"), ("a", b"x"), ("b", b"y")):
                self.assertEqual(await previews.get(None, None, lock, camera, 1, 2), expected)
            self.assertEqual(fetch.await_count, 2)

    async def test_preemption(self):
        previews = thumbs.Previews()
        lock = asyncio.Lock()
        started = asyncio.Event()

        async def slow(*args):
            started.set()
            await asyncio.sleep(10)

        with patch.object(thumbs, "fetch_thumbnail", side_effect=slow):
            job = asyncio.create_task(previews.get(None, None, lock, "a", 1, 2))
            await asyncio.wait_for(started.wait(), 1)
            self.assertIsNone(await previews.get(None, None, lock, "a", 2, 3))
            previews.cancel("a")
            self.assertIsNone(await asyncio.wait_for(job, 1))
            self.assertFalse(lock.locked())
            self.assertFalse(previews.pending)
            self.assertFalse(previews.cache.items)


if __name__ == "__main__":
    unittest.main()
