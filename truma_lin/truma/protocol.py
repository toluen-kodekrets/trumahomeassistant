"""Frames of the 2018+ Truma Combi LIN protocol. No I/O in this module.

Facts are cross-checked between the frames Trumanita sends and the public
notes in mikooflo/truma_inetx, Harry-58/Truma_CP-_Simulator and
olivluca/TruMinus (issue 8). Nothing here comes from Truma.
"""

from __future__ import annotations

from dataclasses import dataclass

ID_COMMAND = 0x20
ID_TEMPERATURES = 0x21
ID_STATUS = 0x22
ID_REQUEST = 0x3C
ID_RESPONSE = 0x3D

SUPPLIER = bytes((0x17, 0x46))
DEVICE_IDS = {"diesel": 0x0320, "gas": 0x0340}

OFF = 0xAAA
# 40 and 60 °C. Boost is hot water with room heating paused.
WATER = {"off": OFF, "eco": 0xC3A, "hot": 0xD02, "boost": 0xD02}
# name: (energy mix byte, power byte, source nibble)
ENERGY = {
    "fuel": (0xFA, 0x00, 1),
    "electric_900": (0x00, 0x09, 2),
    "electric_1800": (0x00, 0x12, 2),
    "mix_900": (0xFA, 0x09, 3),
    "mix_1800": (0xFA, 0x12, 3),
}
FAN_ECO = 0x0B
FAN_HIGH = 0x0D
MIN_TEMP = 5
MAX_TEMP = 30


@dataclass
class Settings:
    """What the user asked for."""

    mode: str = "off"  # off, heat or fan_only
    temperature: float = 20
    heat_fan: str = "eco"  # eco or high, used while heating
    vent_level: int = 1  # 1-10, used in fan_only
    water: str = "off"
    energy: str = "fuel"

    @property
    def active(self) -> bool:
        return self.mode != "off" or self.water != "off"


def protected_id(frame_id: int) -> int:
    bit = lambda n: (frame_id >> n) & 1
    p0 = bit(0) ^ bit(1) ^ bit(2) ^ bit(4)
    p1 = 1 ^ bit(1) ^ bit(3) ^ bit(4) ^ bit(5)
    return frame_id | p0 << 6 | p1 << 7


def checksum(frame_id: int, data: bytes) -> int:
    """Enhanced checksum, or classic for the diagnostic frames."""
    total = sum(data)
    if frame_id < ID_REQUEST:
        total += protected_id(frame_id)
    while total > 0xFF:
        total = (total & 0xFF) + (total >> 8)
    return ~total & 0xFF


def command(settings: Settings) -> bytes:
    """Build the 0x20 operating frame."""
    room = OFF
    fan = 0
    if settings.mode == "heat" and settings.water != "boost":
        target = min(max(settings.temperature, MIN_TEMP), MAX_TEMP)
        room = round((target + 273) * 10)
        fan = FAN_HIGH if settings.heat_fan == "high" else FAN_ECO
    elif settings.mode == "fan_only" and settings.water == "off":
        fan = min(max(settings.vent_level, 1), 10)
    water = WATER[settings.water]
    mix, power, source = ENERGY[settings.energy]
    return bytes(
        (
            room & 0xFF,
            room >> 8 | (water & 0x0F) << 4,
            water >> 4,
            mix,
            power,
            fan << 4 | source,
            0xE0,
            0x0F,
        )
    )


def identify(device_id: int, identifier: int = 0x00) -> bytes:
    """Read by identifier: 0x00 is the product, 0x23 the current fault."""
    return bytes((0x7F, 0x06, 0xB2, identifier)) + SUPPLIER + device_id.to_bytes(2, "little")


def power(device_id: int, on: bool) -> bytes:
    """Ask the heater to start or shut down."""
    return bytes((0x01, 0x06, 0xB8)) + device_id.to_bytes(2, "little") + bytes((on, 0x00, 0xFF))


def is_positive(request: bytes, response: bytes | None) -> bool:
    """A positive answer repeats the service with bit 6 set."""
    return response is not None and response[2] == request[2] | 0x40


def temperatures(data: bytes) -> tuple[float | None, float | None]:
    """Room and water temperature from frame 0x21."""
    room = data[0] | (data[1] & 0x0F) << 8
    water = data[1] >> 4 | data[2] << 4

    def celsius(raw: int) -> float | None:
        value = raw / 10 - 273
        return round(value, 1) if -40 <= value <= 110 else None

    return celsius(room), celsius(water)


def status(data: bytes) -> tuple[float, bool]:
    """Supply voltage and 230 V present from frame 0x22."""
    return data[0] / 10, bool(data[1] & 0x20)


def fault(response: bytes) -> tuple[int, int]:
    """Severity (0 none, 1 warning, 2 fault) and fault number."""
    return response[3], response[4] * 100 + response[5]
