"""A simulated Combi on a pseudo terminal.

It models what the add-on assumes: operating frames only count after a start
command with the heater's own device ID. It does not prove that a real heater
behaves the same way.
"""

import os
import threading
import time
import tty

from truma.protocol import checksum, protected_id


class Combi:
    def __init__(self, device_id=0x0320, echo=True, ignore_first=1):
        self.master, slave = os.openpty()
        tty.setraw(self.master)
        tty.setraw(slave)
        self._slave = slave
        self.port = os.ttyname(slave)
        self.device_id = device_id.to_bytes(2, "little")
        self.echo = echo
        self.ignore = ignore_first
        self.online = True
        self.on = False
        self.applied = None
        self.fault = bytes(3)
        self.temperatures = bytes.fromhex("8cebc20000010000")
        self.frames = []
        self._answer = None
        threading.Thread(target=self._run, daemon=True).start()

    def send(self, data):
        os.write(self.master, data)

    def _run(self):
        buffer = b""
        while True:
            try:
                data = os.read(self.master, 64)
            except OSError:
                return
            if self.echo:
                self.send(data)
            buffer += data
            while (start := buffer.find(b"\x55")) >= 0 and len(buffer) >= start + 2:
                buffer = buffer[start:]
                frame_id = buffer[1] & 0x3F
                assert buffer[1] == protected_id(frame_id)
                if frame_id in (0x20, 0x3C):
                    if len(buffer) < 11:
                        break
                    body, buffer = buffer[2:11], buffer[11:]
                    assert checksum(frame_id, body[:8]) == body[8]
                    self._write(frame_id, body[:8])
                else:
                    buffer = buffer[2:]
                    self._read(frame_id)

    def _write(self, frame_id, data):
        self.frames.append((time.monotonic(), frame_id, data))
        if frame_id == 0x20:
            if self.on:
                self.applied = data
            return
        self._answer = None
        if self.ignore:
            self.ignore -= 1
        elif data[2] == 0xB8 and data[3:5] == self.device_id:
            self.on = bool(data[5])
            self._answer = bytes((1, 6, 0xF8, 0, 0, 0, 0, 0))
        elif data[2] == 0xB2 and data[6:8] == self.device_id:
            detail = self.fault if data[3] == 0x23 else bytes(3)
            self._answer = bytes((1, 6, 0xF2)) + detail + bytes(2)

    def _read(self, frame_id):
        answer = {
            0x21: self.temperatures,
            0x22: bytes.fromhex("7e20000400000000"),
            0x3D: self._answer,
        }.get(frame_id)
        if answer and self.online:
            self.send(answer + bytes((checksum(frame_id, answer),)))
