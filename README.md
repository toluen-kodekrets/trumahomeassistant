# Truma for Home Assistant

Control a Truma Combi from Home Assistant over the LIN bus.

| Add-on | Status |
|---|---|
| [Truma LIN](truma_lin/README.md) | Experimental. Open source, meant to run without a control panel |
| [Trumanita](trumanita/README.md) | The original add-on. Needs an iNet X panel to start the heater |

Use only one of them at a time.

## Installation

1. In Home Assistant, open the add-on store, choose **Repositories** in the menu, and add
   `https://github.com/toluen-kodekrets/trumahomeassistant`.
2. Install the add-on and follow its README.
3. On a Raspberry Pi 5, [enable the UART](docs/uart-raspberry-pi-5.md).

For the wiring, see [inetbox.py](https://github.com/danielfett/inetbox.py).

## More

- [Protocol notes](docs/protocol.md)
- Tests: `pip install pytest pyserial paho-mqtt && pytest tests`

This is a hobby project, not affiliated with or endorsed by Truma. It controls a heater that
burns fuel. Use it at your own risk.
