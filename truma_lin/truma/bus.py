"""LIN master on a serial port."""

from __future__ import annotations

import logging
import time

import serial

from .protocol import checksum, protected_id

_LOGGER = logging.getLogger(__name__)

BREAK_SECONDS = 0.0015
FRAME_GAP = 0.05
RESPONSE_TIMEOUT = 0.15


class ForeignTraffic(Exception):
    """Another master, such as the Truma panel, is using the bus."""


class LinBus:
    def __init__(self, device: str, log_frames: bool = False) -> None:
        self._port = serial.Serial(device, 9600, timeout=0.01)
        self._log_frames = log_frames
        self._heard = b""

    def close(self) -> None:
        self._port.close()

    def quiet_for(self, seconds: float) -> bool:
        """Listen only. Return False as soon as another master sends a header."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            data = self._port.read(64)
            if not data:
                continue
            if self._log_frames:
                _LOGGER.info("heard %s", data.hex(" "))
            # A header is a sync byte and an ID with valid parity. Anything
            # else, such as a wake-up pulse or noise, is not a master.
            self._heard = self._heard[-1:] + data
            for sync, frame_id in zip(self._heard, self._heard[1:]):
                if sync == 0x55 and frame_id == protected_id(frame_id & 0x3F):
                    self._heard = b""
                    return False
        return True

    def _break(self) -> None:
        self._port.break_condition = True
        time.sleep(BREAK_SECONDS)
        self._port.break_condition = False
        time.sleep(0.0005)

    def wake(self) -> None:
        """Wake sleeping devices and give them time to start."""
        self._break()
        time.sleep(1.2)
        self._port.reset_input_buffer()

    def _start(self, payload: bytes) -> None:
        if not self.quiet_for(FRAME_GAP):
            raise ForeignTraffic
        self._break()
        self._port.write(payload)
        self._port.flush()

    def write(self, frame_id: int, data: bytes) -> None:
        frame = bytes((0x55, protected_id(frame_id))) + data + bytes((checksum(frame_id, data),))
        self._start(frame)
        # Transceivers echo what we send; collect the echo before going on.
        echo = b""
        end = time.monotonic() + 0.04
        while time.monotonic() < end and frame not in echo:
            echo += self._port.read(64)
        if self._log_frames:
            _LOGGER.info("sent  %02x: %s", frame_id, data.hex(" "))

    def read(self, frame_id: int) -> bytes | None:
        """Send a header and return the 8 data bytes, if a valid answer came."""
        header = bytes((0x55, protected_id(frame_id)))
        self._start(header)
        received = b""
        end = time.monotonic() + RESPONSE_TIMEOUT
        while time.monotonic() < end:
            received += self._port.read(64)
            # With echo the answer follows the header, without echo it is alone.
            _, found, answer = received.partition(header)
            if not found:
                answer = received.lstrip(b"\0") if len(received) > 9 else received
            if len(answer) >= 9 and checksum(frame_id, answer[:8]) == answer[8]:
                if self._log_frames:
                    _LOGGER.info("read  %02x: %s", frame_id, answer[:8].hex(" "))
                return answer[:8]
        if self._log_frames:
            _LOGGER.info("read  %02x: no valid answer (%s)", frame_id, received.hex(" "))
        return None
