"""Pipe camera playback into an in-memory fragmented MP4 stream."""
import asyncio
import json
from contextlib import aclosing, suppress


async def packets(hass, controller, start, end):
    from pytapo.media_stream._utils import StreamType

    def prepare():
        client = controller.getUserID()
        session = controller.getMediaSession(StreamType.Download)
        session.set_window_size(50)
        return session, client

    session, client = await hass.async_add_executor_job(prepare)
    request = {"type": "request", "seq": 1, "params": {"method": "get",
               "playback": {"client_id": client, "channels": [0, 1],
                            "scale": "1/1", "start_time": str(start),
                            "end_time": str(end), "event_type": [1, 2]}}}
    async with session:
        async with aclosing(session.transceive(json.dumps(request))) as source:
            while True:
                item = await asyncio.wait_for(anext(source, None), 12)
                if item is None:
                    break
                if item.mimetype == "video/mp2t":
                    yield item.plaintext
                elif item.mimetype == "application/json":
                    body = json.loads(item.plaintext).get("params") or {}
                    if body.get("error_code", 0):
                        raise RuntimeError("Camera declined playback")
                    if body.get("status") == "finished":
                        break


async def remux(source, duration, transcode=False):
    # No shell, filenames, playlists or persistent segments.
    codec = (["-vf", "scale=w='min(1280,iw)':h=-2", "-c:v", "libx264",
              "-threads", "2", "-preset", "ultrafast", "-tune", "zerolatency",
              "-pix_fmt", "yuv420p", "-g", "25", "-crf", "24"]
             if transcode else ["-c:v", "copy"])
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-nostdin", "-loglevel", "error", "-fflags", "+genpts",
        "-probesize", "512k", "-analyzeduration", "800000", "-f", "mpegts",
        "-i", "pipe:0", "-map", "0:v:0", "-an", "-t", str(duration), *codec,
        "-movflags", "+empty_moov+default_base_moof+frag_keyframe",
        "-frag_duration", "500000", "-flush_packets", "1", "-f", "mp4", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)

    async def feed():
        try:
            async with aclosing(source):
                async for data in source:
                    proc.stdin.write(data)
                    await proc.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            proc.stdin.close()

    writer = asyncio.create_task(feed())
    try:
        while chunk := await asyncio.wait_for(proc.stdout.read(65536), 18):
            yield chunk
        if writer.done():
            writer.result()
        if await asyncio.wait_for(proc.wait(), 3):
            raise RuntimeError("Video conversion failed")
    finally:
        writer.cancel()
        if proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.kill()
        await asyncio.gather(writer, return_exceptions=True)
        await proc.stdout.read()
        await proc.wait()
