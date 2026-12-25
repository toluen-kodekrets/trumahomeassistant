"""MQTT discovery, states and commands."""

from __future__ import annotations

import json
import logging

import paho.mqtt.client as mqtt

from . import protocol as p

_LOGGER = logging.getLogger(__name__)

BASE = "truma_lin"
AVAILABLE = f"{BASE}/available"
STATE = f"{BASE}/state"
DISCOVERY = "homeassistant"
LEVELS = [str(n) for n in range(1, 11)]

WATER = {"off": "Off", "eco": "Eco (40 °C)", "hot": "Hot (60 °C)"}
ENERGY = {
    "fuel": "Fuel",
    "electric_900": "Electric 900 W",
    "electric_1800": "Electric 1800 W",
    "mix_900": "Mix 900 W",
    "mix_1800": "Mix 1800 W",
}


def discovery() -> dict[str, dict]:
    """Discovery payload per topic."""
    device = {"identifiers": ["truma_lin"], "name": "Truma Combi", "manufacturer": "Truma"}
    value = lambda key: "{{ value_json.%s }}" % key
    entities = {
        "climate/heating": {
            "name": None,
            "modes": ["off", "heat", "fan_only"],
            "mode_command_topic": f"{BASE}/set/mode",
            "mode_state_topic": STATE,
            "mode_state_template": value("mode"),
            "temperature_command_topic": f"{BASE}/set/temperature",
            "temperature_state_topic": STATE,
            "temperature_state_template": value("temperature"),
            "current_temperature_topic": STATE,
            "current_temperature_template": value("room"),
            "fan_modes": ["eco", "high", *LEVELS],
            "fan_mode_command_topic": f"{BASE}/set/fan",
            "fan_mode_state_topic": STATE,
            "fan_mode_state_template": value("fan"),
            "min_temp": p.MIN_TEMP,
            "max_temp": p.MAX_TEMP,
            "temp_step": 1,
            "temperature_unit": "C",
        },
        "select/water": {
            "name": "Hot water",
            "icon": "mdi:water-boiler",
            "command_topic": f"{BASE}/set/water",
            "options": list(WATER.values()),
        },
        "select/energy": {
            "name": "Energy source",
            "icon": "mdi:fire",
            "command_topic": f"{BASE}/set/energy",
            "options": list(ENERGY.values()),
        },
        "sensor/room": {"name": "Room temperature", "device_class": "temperature", "unit_of_measurement": "°C", "state_class": "measurement"},
        "sensor/water_temperature": {"name": "Water temperature", "device_class": "temperature", "unit_of_measurement": "°C", "state_class": "measurement"},
        "sensor/voltage": {"name": "Supply voltage", "device_class": "voltage", "unit_of_measurement": "V", "state_class": "measurement", "entity_category": "diagnostic"},
        "binary_sensor/mains": {"name": "230 V", "device_class": "power"},
        "binary_sensor/powered": {"name": "Start command accepted", "entity_category": "diagnostic"},
        "sensor/fault": {"name": "Fault", "icon": "mdi:alert-circle-outline", "entity_category": "diagnostic"},
        "sensor/connection": {"name": "Connection", "icon": "mdi:lan-connect", "entity_category": "diagnostic"},
    }
    result = {}
    for path, config in entities.items():
        component, key = path.split("/")
        config |= {"unique_id": f"truma_lin_{key}", "device": device, "availability_topic": AVAILABLE}
        if component != "climate":
            config |= {"state_topic": STATE, "value_template": value(key)}
        result[f"{DISCOVERY}/{component}/truma_lin/{key}/config"] = config
    return result


def payload(settings: p.Settings, state) -> dict:
    """State as Home Assistant reads it. "None" means unknown."""
    flag = {True: "ON", False: "OFF", None: "None"}
    if state.severity is None:
        fault = "None"
    elif not state.fault:  # a healthy Combi D E answers severity 2, number 0
        fault = "OK"
    else:
        fault = f"{'W' if state.severity == 1 else 'E'}{state.fault}"
    known = lambda number: "None" if number is None else number
    return {
        "mode": settings.mode,
        "temperature": settings.temperature,
        "fan": str(settings.vent_level) if settings.mode == "fan_only" else settings.heat_fan,
        "water": WATER[settings.water],
        "energy": ENERGY[settings.energy],
        "room": known(state.room),
        "water_temperature": known(state.water),
        "voltage": known(state.voltage),
        "mains": flag[state.mains],
        "powered": flag[state.powered],
        "fault": fault,
        "connection": state.connection,
    }


def parse(key: str, text: str, settings: p.Settings) -> dict:
    """Translate a command to setting changes. Raise ValueError if invalid."""
    if key == "mode" and text in ("off", "heat", "fan_only"):
        return {"mode": text}
    if key == "temperature":
        number = float(text)
        if p.MIN_TEMP <= number <= p.MAX_TEMP:
            return {"temperature": round(number)}
    if key == "fan":
        # Eco and high belong to heating, the levels to ventilation.
        if text in ("eco", "high") and settings.mode != "fan_only":
            return {"heat_fan": text}
        if text in LEVELS and settings.mode != "heat":
            return {"vent_level": int(text)}
    for name, labels in (("water", WATER), ("energy", ENERGY)):
        if key == name:
            for option, label in labels.items():
                if text == label:
                    return {name: option}
    raise ValueError(f"{key}={text}")


class HomeAssistant:
    def __init__(self, host: str, port: int, username: str, password: str) -> None:
        self.heater = None
        if hasattr(mqtt, "CallbackAPIVersion"):  # paho-mqtt 2
            self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, client_id="truma_lin")
        else:
            self._client = mqtt.Client(client_id="truma_lin")
        if username:
            self._client.username_pw_set(username, password)
        self._client.will_set(AVAILABLE, "offline", retain=True)
        self._client.on_connect = self._connected
        self._client.on_message = self._message
        self._address = (host, port)

    def start(self) -> None:
        self._client.connect_async(*self._address)
        self._client.loop_start()

    def stop(self) -> None:
        self._client.publish(AVAILABLE, "offline", retain=True).wait_for_publish(2)
        self._client.disconnect()
        self._client.loop_stop()

    def _connected(self, client, _userdata, _flags, code) -> None:
        if code:
            _LOGGER.error("MQTT refused the connection (code %s)", code)
            return
        _LOGGER.info("Connected to MQTT")
        client.subscribe([(f"{BASE}/set/+", 1), (f"{DISCOVERY}/status", 0)])
        self._announce()

    def _announce(self) -> None:
        for topic, config in discovery().items():
            self._client.publish(topic, json.dumps(config), retain=True)
        self._client.publish(AVAILABLE, "online", retain=True)
        self.publish()

    def publish(self, _state=None) -> None:
        data = payload(self.heater.settings, self.heater.state)
        self._client.publish(STATE, json.dumps(data), retain=True)

    def _message(self, _client, _userdata, message) -> None:
        text = message.payload.decode(errors="replace").strip()
        if message.topic == f"{DISCOVERY}/status":
            if text == "online":
                self._announce()
            return
        if message.retain:
            _LOGGER.warning("Ignored a retained command on %s", message.topic)
            return
        if self.heater.state.connection == "panel_active":
            _LOGGER.warning("Ignored a command: the panel controls the heater")
        else:
            try:
                changes = parse(message.topic.rsplit("/", 1)[1], text, self.heater.settings)
            except ValueError as error:
                _LOGGER.warning("Ignored an invalid command: %s", error)
            else:
                self.heater.update(**changes)
        self.publish()
