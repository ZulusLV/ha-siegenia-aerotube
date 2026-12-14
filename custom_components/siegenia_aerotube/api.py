"""Async WebSocket client for Siegenia smart devices (AEROTUBE, AEROPAC, ...).

Protocol (reverse engineered from the device's own web UI):
    wss://<host>:443/WebSocket
    -> {"command": "login", "user": "...", "password": "...", "long_life": false, "id": 1}
    <- {"id": 1, "status": "ok", "data": {"token": "...", "isadmin": true}}
    -> {"command": "getDeviceParams", "id": 2}
    -> {"command": "setDeviceParams", "params": {"fanpower": 50}, "id": 3}
The device may also push unsolicited {"command": "deviceParams", "data": {...}}.

This module only depends on aiohttp, so it can be used outside Home Assistant.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 10


SENSITIVE_KEYS = frozenset({"password", "token"})


def redact(value: Any) -> Any:
    """Return a copy with every "password"/"token" value masked, at any depth."""
    if isinstance(value, dict):
        return {k: ("***" if k in SENSITIVE_KEYS else redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


class SiegeniaError(Exception):
    """Generic communication error."""


class SiegeniaAuthError(SiegeniaError):
    """Login rejected."""


class SiegeniaCommandError(SiegeniaError):
    """The device answered, but rejected the command (bad param, unknown command...).

    The connection is fine, so this is not retried with a reconnect.
    """


class SiegeniaClient:
    """Keeps one authenticated WebSocket open and multiplexes requests by id."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        session: aiohttp.ClientSession,
        port: int = 443,
        timeout: float = DEFAULT_TIMEOUT,
        verify_ssl: bool = False,
    ) -> None:
        self._url = f"wss://{host}:{port}/WebSocket"
        self._username = username
        self._password = password
        self._session = session
        self._timeout = timeout
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._reader: asyncio.Task | None = None
        self._pending: dict[int, asyncio.Future] = {}
        self._next_id = 0
        self._connect_lock = asyncio.Lock()
        self._push_listeners: list[Callable[[dict[str, Any]], None]] = []
        # The devices ship a self-signed certificate. ssl=False lets aiohttp use its
        # own pre-built "no verification" context, so nothing blocking (loading CA
        # files from disk) happens on the event loop.
        self._ssl: bool | None = None if verify_ssl else False

    # ------------------------------------------------------------------ public

    @property
    def connected(self) -> bool:
        return self._ws is not None and not self._ws.closed

    def add_push_listener(self, cb: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """Register a callback for unsolicited deviceParams pushes."""
        self._push_listeners.append(cb)
        return lambda: self._push_listeners.remove(cb)

    async def get_device(self) -> dict[str, Any]:
        return await self.request("getDevice")

    async def get_params(self) -> dict[str, Any]:
        return await self.request("getDeviceParams")

    async def get_state(self) -> dict[str, Any]:
        return await self.request("getDeviceState")

    async def get_details(self) -> dict[str, Any]:
        return await self.request("getDeviceDetails")

    async def set_params(self, params: dict[str, Any]) -> dict[str, Any]:
        return await self.request("setDeviceParams", params)

    async def set_active(self, active: bool) -> dict[str, Any]:
        return await self.set_params({"devicestate": {"deviceactive": bool(active)}})

    async def keepalive(self) -> None:
        await self.request("keepAlive", {"extend_session": True})

    async def request(self, command: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send a command, (re)connecting and logging in when needed. Retries once."""
        try:
            await self._ensure_connected()
            return await self._send(command, params)
        except (SiegeniaAuthError, SiegeniaCommandError):
            raise
        except (SiegeniaError, aiohttp.ClientError, asyncio.TimeoutError, ConnectionError) as err:
            _LOGGER.debug("%s failed (%s), reconnecting and retrying once", command, err)
            await self.close()
            await self._ensure_connected()
            return await self._send(command, params)

    async def close(self) -> None:
        ws, reader = self._ws, self._reader
        self._ws = None
        self._reader = None
        if reader and reader is not asyncio.current_task():
            reader.cancel()
            try:
                await reader
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        if ws and not ws.closed:
            await ws.close()
        for fut in self._pending.values():
            if not fut.done():
                fut.set_exception(SiegeniaError("connection closed"))
        self._pending.clear()

    # ----------------------------------------------------------------- private

    async def _ensure_connected(self) -> None:
        async with self._connect_lock:
            if self.connected:
                return
            try:
                async with asyncio.timeout(self._timeout):
                    self._ws = await self._session.ws_connect(self._url, ssl=self._ssl, heartbeat=30)
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError) as err:
                raise SiegeniaError(f"cannot connect to {self._url}: {err}") from err
            self._reader = asyncio.create_task(self._read_loop())
            resp = await self._send(
                "login",
                extra={"user": self._username, "password": self._password, "long_life": False},
                check=False,
            )
            if resp.get("status") != "ok":
                await self.close()
                raise SiegeniaAuthError(f"login failed: {resp.get('status')}")

    async def _send(
        self,
        command: str,
        params: dict[str, Any] | None = None,
        extra: dict[str, Any] | None = None,
        check: bool = True,
    ) -> dict[str, Any]:
        if not self.connected:
            raise SiegeniaError("not connected")
        self._next_id += 1
        req_id = self._next_id
        msg: dict[str, Any] = {"command": command, "id": req_id}
        if params is not None:
            msg["params"] = params
        if extra:
            msg.update(extra)
        fut: asyncio.Future = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut
        _LOGGER.debug("-> %s", redact(msg))
        try:
            await self._ws.send_str(json.dumps(msg))
            async with asyncio.timeout(self._timeout):
                resp = await fut
        except TimeoutError as err:
            # Callers only handle SiegeniaError; a bare TimeoutError would surface as
            # an unknown error in the config flow and skip the setup retry.
            raise SiegeniaError(f"{command}: no reply within {self._timeout} s") from err
        except (aiohttp.ClientError, ConnectionError) as err:
            raise SiegeniaError(f"{command}: send failed: {err}") from err
        finally:
            self._pending.pop(req_id, None)
        if not check:
            return resp
        status = resp.get("status")
        if status == "not_authorized" or status == "not authorized":
            await self.close()
            raise SiegeniaError("session expired")
        if status != "ok":
            raise SiegeniaCommandError(f"{command} returned status {status!r}: {redact(resp)}")
        return resp.get("data") or {}

    async def _read_loop(self) -> None:
        ws = self._ws
        try:
            async for msg in ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    if msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                        break
                    continue
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    _LOGGER.debug("ignoring non-JSON frame (%d bytes)", len(msg.data))
                    continue
                _LOGGER.debug("<- %s", redact(data))
                fut = self._pending.get(data.get("id"))
                if fut is not None and not fut.done():
                    fut.set_result(data)
                elif data.get("command") == "deviceParams" and isinstance(data.get("data"), dict):
                    for cb in list(self._push_listeners):
                        try:
                            cb(data["data"])
                        except Exception:  # noqa: BLE001
                            _LOGGER.exception("push listener failed")
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("reader stopped: %s", err)
        finally:
            # Only clean up if we are still the current connection; a reconnect may
            # already have replaced us and own the pending requests.
            if self._ws is ws:
                self._ws = None
                for fut in self._pending.values():
                    if not fut.done():
                        fut.set_exception(SiegeniaError("connection lost"))
