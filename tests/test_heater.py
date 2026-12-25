import threading
import time

import pytest
from simulator import Combi

from truma import heater as h
from truma.bus import LinBus
from truma.heater import Heater

PANEL = bytes.fromhex("0055 20 72 ab aa fa 00 b1 e0 0f 7a")


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(h, "STARTUP_LISTEN", 0.3)
    monkeypatch.setattr(h, "PANEL_GONE", 1)
    monkeypatch.setattr(h, "SHUTDOWN_DELAY", 2)
    monkeypatch.setattr(h, "IDLE_PAUSE", 0.5)


@pytest.fixture
def start():
    running = []

    def _start(combi, model="auto"):
        heater = Heater(LinBus(combi.port), model, lambda state: None)
        thread = threading.Thread(target=heater.run)
        thread.start()
        running.append((heater, thread))
        return heater

    yield _start
    for heater, thread in running:
        heater.stop()
        thread.join(10)
        assert not thread.is_alive()


def wait(condition, seconds=12):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.mark.parametrize("echo", [True, False])
@pytest.mark.parametrize("model, device_id", [("diesel", 0x0320), ("gas", 0x0340)])
def test_starts_without_a_panel(start, model, device_id, echo):
    combi = Combi(device_id, echo)
    heater = start(combi)
    assert wait(lambda: heater.state.connection == "connected")
    assert heater.state.model == model
    assert not combi.on
    heater.update(mode="heat", temperature=21)
    assert wait(lambda: combi.applied and combi.applied.hex() == "7cabaafa00b1e00f")
    assert wait(lambda: heater.state.powered)
    assert (heater.state.room, heater.state.water) == (22.6, 38.8)
    assert (heater.state.voltage, heater.state.mains) == (12.6, True)


def test_wrong_model_never_starts_the_heater(start):
    combi = Combi(0x0320)
    heater = start(combi, "gas")
    heater.update(mode="heat")
    assert not wait(lambda: combi.on, 4)
    assert heater.state.connection == "searching"


def test_off_stops_the_fan_before_shutting_down(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="fan_only", vent_level=5)
    assert wait(lambda: combi.applied and combi.applied[5] >> 4 == 5)
    heater.update(mode="off")
    assert wait(lambda: combi.applied[5] >> 4 == 0)
    assert combi.on
    assert wait(lambda: not combi.on)
    assert heater.state.powered is False or wait(lambda: heater.state.powered is False)


def test_water_without_room_heating(start):
    combi = Combi()
    heater = start(combi)
    heater.update(water="eco")
    assert wait(lambda: combi.applied and combi.applied.hex() == "aaaac3fa0001e00f")


def test_stays_silent_while_a_panel_is_active(start):
    combi = Combi()
    combi.send(PANEL)
    heater = start(combi)
    for _ in range(8):
        combi.send(PANEL)
        time.sleep(0.2)
    assert heater.state.connection == "panel_active"
    assert not combi.frames
    assert wait(lambda: heater.state.connection == "connected")


def test_panel_takes_over_and_old_settings_are_dropped(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat")
    assert wait(lambda: combi.applied)
    for _ in range(20):
        combi.send(PANEL)
        time.sleep(0.05)
    assert wait(lambda: heater.state.connection == "panel_active", 2)
    sent = len(combi.frames)
    time.sleep(0.3)
    assert len(combi.frames) == sent
    assert wait(lambda: heater.state.connection == "connected")
    assert not heater.settings.active


def test_noise_is_not_a_panel(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat")
    assert wait(lambda: combi.applied)
    for _ in range(20):
        combi.send(b"\x00\x80")
        time.sleep(0.05)
    assert heater.state.connection == "connected"
    assert heater.settings.mode == "heat"


def test_reconnects_and_restores_settings_after_a_power_cut(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat")
    assert wait(lambda: combi.on)
    combi.online = False
    combi.on, combi.ignore = False, 1
    assert wait(lambda: heater.state.connection == "searching", 20)
    combi.online = True
    combi.on = False
    assert wait(lambda: combi.on, 20)


def test_reports_faults(start):
    combi = Combi()
    combi.fault = bytes((2, 5, 4))
    heater = start(combi)
    assert wait(lambda: (heater.state.severity, heater.state.fault) == (2, 504))


def test_stopping_the_add_on_turns_the_heater_off(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat")
    assert wait(lambda: combi.on)
    heater.stop()
    assert wait(lambda: not combi.on)


HOT_WITH_HEATING = "722bd0fa00b1e00f"
BOOST = "aa2ad0fa0001e00f"


def test_boost_ends_when_the_water_is_hot(start):
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat", water="boost")
    assert wait(lambda: combi.applied and combi.applied.hex() == BOOST)
    assert wait(lambda: heater.state.boost_minutes == 40)
    combi.temperatures = bytes.fromhex("8cfbcf0000010000")  # 59.7 °C water
    assert wait(lambda: combi.applied.hex() == HOT_WITH_HEATING)
    assert (heater.settings.water, heater.state.boost_minutes) == ("hot", 0)


def test_boost_ends_after_the_time_limit(start, monkeypatch):
    monkeypatch.setattr(h, "BOOST_SECONDS", 3)
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat", water="boost")
    assert wait(lambda: combi.applied and combi.applied.hex() == BOOST)
    assert wait(lambda: combi.applied.hex() == HOT_WITH_HEATING)


def test_off_during_boost_stays_off(start, monkeypatch):
    monkeypatch.setattr(h, "BOOST_SECONDS", 2)
    combi = Combi()
    heater = start(combi)
    heater.update(mode="heat", water="boost")
    assert wait(lambda: combi.applied and combi.applied.hex() == BOOST)
    heater.update(mode="off", water="off")
    assert wait(lambda: not combi.on)
    assert not heater.settings.active
    assert heater.state.boost_minutes == 0
