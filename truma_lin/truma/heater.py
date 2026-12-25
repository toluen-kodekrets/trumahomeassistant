"""Start-up and operating cycle of the heater."""

from __future__ import annotations

import logging
import math
import threading
import time
from dataclasses import dataclass, replace

from . import protocol as p
from .bus import ForeignTraffic, LinBus

_LOGGER = logging.getLogger(__name__)

ACTIVE_PAUSE = 0.3
IDLE_PAUSE = 10
STARTUP_LISTEN = 3
PANEL_GONE = 30
# Keep the heater on for a while after "off", so it receives fan level 0.
SHUTDOWN_DELAY = 20
MAX_MISSED = 5
# Truma's panels give water priority for at most 40 minutes. The heater itself
# knows nothing about boost, so it has to be ended here.
BOOST_SECONDS = 40 * 60
BOOST_DONE = 58  # °C, just below the 60 °C target


@dataclass(frozen=True)
class State:
    connection: str = "starting"  # starting, searching, connected or panel_active
    model: str | None = None
    powered: bool | None = None
    room: float | None = None
    water: float | None = None
    voltage: float | None = None
    mains: bool | None = None
    severity: int | None = None
    fault: int | None = None
    boost_minutes: int = 0


class Heater:
    def __init__(self, bus: LinBus, model: str, on_state) -> None:
        self._bus = bus
        self._models = [model] if model in p.DEVICE_IDS else list(p.DEVICE_IDS)
        self._on_state = on_state
        self._lock = threading.Lock()
        self._changed = threading.Event()
        self._stop = threading.Event()
        self._settings = p.Settings()
        self._last_active: float | None = None
        self._boost_ends: float | None = None
        self._missed = 0
        self.state = State()

    @property
    def settings(self) -> p.Settings:
        with self._lock:
            return replace(self._settings)

    def update(self, **changes) -> None:
        with self._lock:
            self._settings = replace(self._settings, **changes)
            if "water" in changes:
                self._boost_ends = None
        self._changed.set()

    def stop(self) -> None:
        self._stop.set()
        self._changed.set()

    def _set(self, **changes) -> None:
        state = replace(self.state, **changes)
        if state != self.state:
            self.state = state
            self._on_state(state)

    def run(self) -> None:
        listen = STARTUP_LISTEN
        while not self._stop.is_set():
            if not self._bus.quiet_for(listen):
                self._panel_active()
                listen = PANEL_GONE
                continue
            listen = 0
            try:
                if self.state.connection != "connected":
                    self._connect()
                else:
                    self._cycle()
            except ForeignTraffic:
                self._panel_active()
                listen = PANEL_GONE
        self._shut_down()

    def _shut_down(self) -> None:
        """Do not leave the heater running with nobody in control."""
        if self.state.connection != "connected":
            return
        try:
            for _ in range(3):
                self._bus.write(p.ID_COMMAND, p.command(p.Settings()))
                self._request(p.power(p.DEVICE_IDS[self.state.model], False))
        except ForeignTraffic:
            pass

    def _panel_active(self) -> None:
        """Never compete with a panel: drop our settings and only listen."""
        if self.state.connection != "panel_active":
            _LOGGER.warning("Another LIN master is active; listening only")
        # The panel decides now. Do not resume old settings when it leaves.
        with self._lock:
            self._settings = replace(self._settings, mode="off", water="off")
        self._last_active = None
        self._set(connection="panel_active", powered=None)

    def _request(self, request: bytes) -> bytes | None:
        self._bus.write(p.ID_REQUEST, request)
        response = self._bus.read(p.ID_RESPONSE)
        return response if p.is_positive(request, response) else None

    def _connect(self) -> None:
        self._set(connection="searching", powered=None)
        self._bus.wake()
        for model in self._models:
            # The first request after waking up is often left unanswered.
            for _ in range(3):
                if self._request(p.identify(p.DEVICE_IDS[model])):
                    _LOGGER.info("Found a %s Combi", model)
                    self._missed = 0
                    self._set(connection="connected", model=model)
                    return
        _LOGGER.warning("No answer from the heater; trying again")
        self._pause(5)

    def _cycle(self) -> None:
        settings = self.settings
        device_id = p.DEVICE_IDS[self.state.model]
        now = time.monotonic()
        if settings.active:
            self._last_active = now
        on = self._last_active is not None and now - self._last_active < SHUTDOWN_DELAY

        if not on:
            self._bus.wake()
        accepted = self._request(p.power(device_id, on)) is not None
        self._bus.write(p.ID_COMMAND, p.command(settings))
        changes = {}
        if data := self._bus.read(p.ID_TEMPERATURES):
            changes["room"], changes["water"] = p.temperatures(data)
        if status := self._bus.read(p.ID_STATUS):
            changes["voltage"], changes["mains"] = p.status(status)
        if fault := self._request(p.identify(device_id, 0x23)):
            changes["severity"], changes["fault"] = p.fault(fault)
        if accepted:
            changes["powered"] = on

        answered = accepted or data or status or fault
        self._missed = 0 if answered else self._missed + 1
        if self._missed >= MAX_MISSED:
            _LOGGER.warning("Lost contact with the heater")
            self._set(connection="searching", powered=None)
            return
        self._set(**changes)
        self._update_boost(changes.get("water"))
        self._pause(ACTIVE_PAUSE if on else IDLE_PAUSE)

    def _update_boost(self, water: float | None) -> None:
        """Return to hot water and room heating when boost is done."""
        with self._lock:
            left = 0.0
            finished = False
            if self._settings.water == "boost":
                now = time.monotonic()
                if self._boost_ends is None:
                    self._boost_ends = now + BOOST_SECONDS
                left = self._boost_ends - now
                if left <= 0 or (water is not None and water >= BOOST_DONE):
                    self._settings = replace(self._settings, water="hot")
                    self._boost_ends = None
                    left = 0.0
                    finished = True
        self._set(boost_minutes=math.ceil(left / 60))
        if finished:
            _LOGGER.info("Boost finished")
            self._on_state(self.state)

    def _pause(self, seconds: float) -> None:
        """Wait, but react to new settings and to a panel at once."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0 and not self._changed.is_set():
            if not self._bus.quiet_for(min(left, 0.1)):
                raise ForeignTraffic
        self._changed.clear()
