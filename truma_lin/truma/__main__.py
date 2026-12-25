"""Add-on entry point."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import urllib.request

from .bus import LinBus
from .heater import Heater
from .homeassistant import HomeAssistant, Labels

_LOGGER = logging.getLogger("truma")


def supervisor_mqtt() -> dict:
    """Broker details from Home Assistant's MQTT service."""
    request = urllib.request.Request(
        "http://supervisor/services/mqtt",
        headers={"Authorization": f"Bearer {os.environ['SUPERVISOR_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)["data"]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with open(os.environ.get("TRUMA_OPTIONS", "/data/options.json"), encoding="utf-8") as file:
        options = json.load(file)

    if options.get("mqtt_host"):
        broker = {key: options.get(f"mqtt_{key}") for key in ("host", "port", "username", "password")}
    else:
        try:
            broker = supervisor_mqtt()
        except (KeyError, OSError) as error:
            sys.exit(f"No MQTT broker found ({error!r}). Fill in mqtt_host in the add-on settings.")

    bus = LinBus(options["uart_device"], options.get("log_frames", False))
    home_assistant = HomeAssistant(
        broker["host"],
        int(broker["port"]),
        broker.get("username") or "",
        broker.get("password") or "",
        Labels(
            options.get("language", "en"),
            options.get("heater_model", "auto"),
            int(options.get("max_electric_power", 900)),
        ),
    )
    heater = Heater(bus, options.get("heater_model", "auto"), home_assistant.publish)
    heater.update(energy=options.get("start_energy", "fuel"))
    home_assistant.heater = heater
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: heater.stop())

    home_assistant.start()
    try:
        heater.run()
    finally:
        home_assistant.stop()
        bus.close()


if __name__ == "__main__":
    main()
