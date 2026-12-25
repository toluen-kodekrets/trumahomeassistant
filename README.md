# Truma for Home Assistant

Control a Truma Combi from Home Assistant over the LIN bus.

**[PanelFree](truma_lin/README.md)** is a Home Assistant add-on that runs a 2018 or newer Combi as
the LIN master, so no control panel is needed. It finds the heater by itself and shows up in Home
Assistant through MQTT discovery.

It is in beta. This is what has been tried on a real heater, a Combi D E:

| Function | Status |
|---|---|
| Start without a panel, also after restarting the Raspberry Pi | Works |
| Ventilation and off | Works |
| Electric room heating, 900 W and 1800 W | Works (short tests) |
| Diesel and mixed mode | Not tested |
| Hot water and boost | Not tested |
| Start after the heater has lost power | Not tested |
| Gas models | Not tested |

Reports from other heaters are very welcome.

## Installation

1. In Home Assistant, open the add-on store, choose **Repositories** in the menu, and add
   `https://github.com/toluen-kodekrets/trumahomeassistant`.
2. Install the add-on and follow its README.
3. On a Raspberry Pi 5, [enable the UART](docs/uart-raspberry-pi-5.md).

For the wiring, see [inetbox.py](https://github.com/danielfett/inetbox.py).

## More

- [Protocol notes](docs/protocol.md)
- Tests: `pip install pytest pyserial paho-mqtt && pytest tests`

## Trumanita add-on (deprecated)

This repository started as an add-on for [Trumanita](https://github.com/vincentgloss/trumanita) by
vincentgloss, which showed that the heater could be controlled over LIN. That
[add-on](trumanita/README.md) is deprecated. Use PanelFree instead, because with Trumanita:

- the iNet X panel had to start the heater first (seen on a Combi D E)
- 5–8 °C is sent to the heater as about 31–34 °C

Never run both at the same time.

## License

[MIT](LICENSE). Trumanita is a separate GPL-3.0 project, downloaded when its add-on is built.

This is a hobby project, not affiliated with or endorsed by Truma. It controls a heater that
burns fuel. Use it at your own risk.
