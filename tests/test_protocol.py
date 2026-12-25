import pytest

from truma import protocol as p
from truma.protocol import Settings

# Operating frames sent by Trumanita for the same settings, recorded by
# running its published binary in an emulator.
TRUMANITA = [
    (Settings("heat"), "72 ab aa fa 00 b1 e0 0f"),
    (Settings("heat", heat_fan="high"), "72 ab aa fa 00 d1 e0 0f"),
    (Settings("heat", 9), "04 ab aa fa 00 b1 e0 0f"),
    (Settings("heat", 29), "cc ab aa fa 00 b1 e0 0f"),
    (Settings("heat", energy="electric_900"), "72 ab aa 00 09 b2 e0 0f"),
    (Settings("heat", energy="electric_1800"), "72 ab aa 00 12 b2 e0 0f"),
    (Settings("heat", water="eco"), "72 ab c3 fa 00 b1 e0 0f"),
    (Settings(water="eco"), "aa aa c3 fa 00 01 e0 0f"),
    (Settings("fan_only", vent_level=1), "aa aa aa fa 00 11 e0 0f"),
    (Settings("fan_only", vent_level=10), "aa aa aa fa 00 a1 e0 0f"),
]


@pytest.mark.parametrize("settings, frame", TRUMANITA)
def test_command(settings, frame):
    assert p.command(settings).hex(" ") == frame


@pytest.mark.parametrize("target", range(p.MIN_TEMP, p.MAX_TEMP + 1))
def test_target_temperature_round_trip(target):
    # Trumanita fails this below 9: it asks for 30.6 instead of 5 degrees.
    assert p.temperatures(p.command(Settings("heat", target)))[0] == target


def test_boost_pauses_room_heating():
    assert p.command(Settings("heat", 20, water="boost")).hex(" ") == "aa 2a d0 fa 00 01 e0 0f"


def test_off_stops_the_fan():
    assert p.command(Settings("off", vent_level=5, heat_fan="high"))[5] >> 4 == 0


def test_protected_ids():
    ids = {0x20: 0x20, 0x21: 0x61, 0x22: 0xE2, 0x3C: 0x3C, 0x3D: 0x7D}
    assert {i: p.protected_id(i) for i in ids} == ids


def test_checksums_match_trumanita():
    assert p.checksum(0x20, bytes.fromhex("72abaafa00b1e00f")) == 0x7A
    assert p.checksum(0x3C, bytes.fromhex("0106b840030100ff")) == 0xFB


def test_start_command_uses_the_diesel_id():
    assert p.power(p.DEVICE_IDS["diesel"], True).hex(" ") == "01 06 b8 20 03 01 00 ff"


def test_fault_number():
    assert p.fault(bytes.fromhex("0106f2020511ca0a")) == (2, 517)
