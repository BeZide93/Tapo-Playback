"""Authenticated local Tapo recording playback for Home Assistant."""
import asyncio
import logging
from pathlib import Path
import secrets
from contextlib import aclosing
from datetime import date
from time import monotonic

import voluptuous as vol
from aiohttp import web
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api as ws
from homeassistant.components.http import HomeAssistantView, KEY_HASS, KEY_HASS_USER, StaticPathConfig
from homeassistant.helpers import entity_registry as er

from .events import clip_categories
from .stream import packets, remux
from .thumbnails import Previews

DOMAIN = "tapo_playback"
LOG = logging.getLogger(__name__)


def device(hass, user, entity):
    state = hass.data[DOMAIN]
    if not state["active"] or not user or not user.is_active:
        raise web.HTTPForbidden()
    if not user.permissions.check_entity(entity, POLICY_READ):
        raise web.HTTPForbidden()
    entry = er.async_get(hass).async_get(entity)
    if not entry or entry.platform != "tapo_control" or not entity.startswith("camera."):
        raise web.HTTPNotFound()
    dev = hass.data.get("tapo_control", {}).get(entry.config_entry_id)
    if not dev or not dev.get("controller"):
        raise web.HTTPServiceUnavailable()
    return dev, entry.config_entry_id


async def clips(hass, user, entity, day, *, include_events=False):
    dev, key = device(hass, user, entity)
    date.fromisoformat(day)
    lock = hass.data[DOMAIN]["locks"].setdefault(key, asyncio.Lock())
    previews = hass.data[DOMAIN]["previews"]
    if key in previews.pending:
        previews.cancel(key)
    elif lock.locked():
        raise web.HTTPConflict()
    async with lock:
        try:
            rows = await asyncio.wait_for(hass.async_add_executor_job(
                dev["controller"].getRecordings, day.replace("-", "")), 25)
        except Exception as exc:
            if "-71105" not in str(exc):
                raise
            rows = []
        offset = int(dev.get("timezoneOffset") or 0)
        result = set()
        for row in rows or []:
            for record in row.values():
                if isinstance(record, dict) and "startTime" in record and "endTime" in record:
                    start, end = int(record["startTime"]), int(record["endTime"])
                    if end > start:
                        result.add((start, end))
        ordered = sorted(result, reverse=True)
        matches = {}
        if include_events:
            try:
                matches = await clip_categories(hass, dev["controller"], ordered[:3000])
            except Exception as exc:
                # The SD card list is usable even if detection metadata is not.
                LOG.debug("Event filters unavailable (%s)", type(exc).__name__)
    return ordered, offset, matches


@ws.websocket_command({vol.Required("type"): DOMAIN + "/list",
                       vol.Required("entity_id"): str, vol.Required("day"): str})
@ws.async_response
async def list_clips(hass, connection, msg):
    try:
        user, entity = connection.user, msg["entity_id"]
        rows, offset, matches = await clips(hass, user, entity, msg["day"], include_events=True)
        tokens = hass.data[DOMAIN]["tokens"]
        now = monotonic()
        for token, value in list(tokens.items()):
            if value[0] < now:
                tokens.pop(token)
        result = []
        for start, end in rows[:3000]:
            token = secrets.token_urlsafe(24)
            tokens[token] = (now + 1800, user.id, entity, start, end)
            result.append({"start": start-offset, "duration": end-start, "token": token,
                           "events": matches.get((start, end), [])})
        while len(tokens) > 16000:
            del tokens[next(iter(tokens))]
        connection.send_result(msg["id"], {"clips": result, "total": len(rows)})
    except Exception as exc:
        connection.send_error(msg["id"], "playback_list", "SD-Karte nicht erreichbar oder Kamera belegt (" + type(exc).__name__ + ").")


async def media(hass, user, entity, start, end, transcode):
    dev, key = device(hass, user, entity)
    lock = hass.data[DOMAIN]["locks"].setdefault(key, asyncio.Lock())
    previews = hass.data[DOMAIN]["previews"]
    if key in previews.pending:
        previews.cancel(key)
    elif lock.locked():
        raise web.HTTPConflict()
    duration = end - start
    async with lock, asyncio.timeout(duration + 25):
        source = packets(hass, dev["controller"], start, end)
        async with aclosing(remux(source, duration, transcode)) as output:
            async for chunk in output:
                yield chunk


@ws.websocket_command({vol.Required("type"): DOMAIN + "/probe",
                       vol.Required("entity_id"): str, vol.Required("day"): str,
                       vol.Optional("transcode", default=False): bool,
                       vol.Optional("preview", default=False): bool})
@ws.require_admin
@ws.async_response
async def probe(hass, connection, msg):
    """Test only the latest clip, reporting metadata, never footage."""
    try:
        entity = msg["entity_id"]
        rows, _, _ = await clips(hass, connection.user, entity, msg["day"])
        info = {"count": len(rows)}
        if rows:
            start, end = rows[0]
            if msg["preview"]:
                # Report metadata only. Never return images in diagnostics.
                jpeg = await thumbnail(hass, connection.user, entity, start, end)
                info.update(preview_bytes=len(jpeg or b""), jpeg=bool(jpeg))
                connection.send_result(msg["id"], info)
                return
            sample = bytearray()
            async with aclosing(media(hass, connection.user, entity, start,
                                      min(end, start+6), msg["transcode"])) as stream:
                async for chunk in stream:
                    sample.extend(chunk)
                    if b"mdat" in sample or len(sample) > 4000000:
                        break
            info.update(bytes=len(sample), fragment=b"moof" in sample and b"mdat" in sample,
                        h264=b"avcC" in sample, hevc=b"hvcC" in sample)
        connection.send_result(msg["id"], info)
    except Exception as exc:
        connection.send_error(msg["id"], "probe", type(exc).__name__)


def resolve_ticket(hass, user, body):
    if not isinstance(body, dict) or user is None:
        raise web.HTTPForbidden()
    ticket = hass.data[DOMAIN]["tokens"].get(str(body.get("token")))
    if not ticket or ticket[0] <= monotonic() or ticket[1] != user.id:
        raise web.HTTPForbidden()
    return ticket[2:]


async def thumbnail(hass, user, entity, start, end):
    # Check live permissions before every cache lookup, including cache hits.
    dev, key = device(hass, user, entity)
    state = hass.data[DOMAIN]
    lock = state["locks"].setdefault(key, asyncio.Lock())
    return await state["previews"].get(hass, dev["controller"], lock, key, start, end)


class Thumbnail(HomeAssistantView):
    url = "/api/tapo_playback/thumbnail"
    name = "api:tapo_playback:thumbnail"
    requires_auth = True

    async def post(self, request):
        hass, user = request.app[KEY_HASS], request[KEY_HASS_USER]
        args = resolve_ticket(hass, user, await request.json())
        headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
        try:
            jpeg = await thumbnail(hass, user, *args)
        except web.HTTPException:
            raise
        except Exception as exc:
            LOG.debug("Preview unavailable (%s)", type(exc).__name__)
            return web.Response(status=503, headers=headers)
        if jpeg is None:
            return web.Response(status=409, headers=headers)
        if not jpeg:
            return web.Response(status=204, headers=headers)
        return web.Response(body=jpeg, content_type="image/jpeg", headers=headers)


class Video(HomeAssistantView):
    url = "/api/tapo_playback/video"
    name = "api:tapo_playback:video"
    requires_auth = True

    async def post(self, request):
        hass = request.app[KEY_HASS]
        user = request[KEY_HASS_USER]
        body = await request.json()
        entity, start, end = resolve_ticket(hass, user, body)
        skip = int(body.get("skip", 0))
        if not 0 <= skip < end-start:
            raise web.HTTPBadRequest()
        response = web.StreamResponse(headers={"Content-Type": "video/mp4",
            "Cache-Control": "private, no-store", "X-Accel-Buffering": "no"})
        try:
            async with aclosing(media(hass, user, entity, start+skip, end,
                                      body.get("transcode") is True)) as stream:
                async for chunk in stream:
                    if not response.prepared:
                        await response.prepare(request)
                    await asyncio.wait_for(response.write(chunk), 12)
            if not response.prepared:
                raise web.HTTPBadGateway()
            await response.write_eof()
        except web.HTTPException:
            raise
        except ConnectionError:
            if not response.prepared:
                raise web.HTTPBadGateway() from None
        except Exception as exc:
            LOG.warning("Playback interrupted (%s)", type(exc).__name__)
            if not response.prepared:
                raise web.HTTPBadGateway() from None
            response.force_close()
        return response


async def async_setup_entry(hass, entry):
    if DOMAIN not in hass.data:
        card = Path(__file__).parent / "frontend" / "tapo-playback.js"
        await hass.http.async_register_static_paths([
            StaticPathConfig("/tapo_playback/tapo-playback.js", str(card), False)
        ])
        hass.data[DOMAIN] = {"tokens": {}, "locks": {}, "previews": Previews(), "active": False}
        ws.async_register_command(hass, list_clips)
        ws.async_register_command(hass, probe)
        hass.http.register_view(Video())
        hass.http.register_view(Thumbnail())
    hass.data[DOMAIN]["active"] = True
    return True


async def async_unload_entry(hass, entry):
    hass.data[DOMAIN]["active"] = False
    hass.data[DOMAIN]["tokens"].clear()
    hass.data[DOMAIN]["previews"].clear()
    return True
