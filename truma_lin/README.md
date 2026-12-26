# PanelFree

Controls a Truma Combi (2018 and newer, gas or diesel, with or without E) as the LIN master.

> **Beta.** Ventilation, off and electric room heating (900 and 1800 W) have been verified on a
> Combi D E without a panel. So has a start after a complete power cut. Diesel, mixed mode, hot water
> and gas models have not. Do the first test while you are in the vehicle, with the
> original panel within reach.

## Setup

1. Stop the Trumanita add-on and unplug the panel. A LIN bus can only have one master.
2. Set `heater_model` to `diesel` or `gas`, or leave it on `auto`.
3. Set `uart_device`. Leave `mqtt_host` empty to use Home Assistant's own broker.
4. Start the add-on. The **Truma Combi** device appears by itself; no YAML is needed.

## First test

1. Turn on `log_frames`, start the add-on and wait for **Connection** to show `connected`.
2. Choose ventilation, level 1. **Start command accepted** should turn on and the fan start.
3. Choose off. The fan should stop, and the heater shut down about 20 seconds later.
4. Then try heating and hot water.

If something fails, stop the add-on and save its log.

## Behaviour

- Everything is off when the add-on starts, and the heater is told to shut down when it stops.
  **After a restart or power cut, heating does not resume by itself.** Do not rely on it as the
  only frost protection.
- If a panel is active on the bus, the add-on goes silent and drops its settings. It takes over
  again, switched off, after 30 seconds of silence.
- **Off turns off everything, hot water included.** For hot water without room heating, choose
  the water mode after choosing off.
- Energy source and hot water can be set from their own selects, or as the preset and swing mode
  of the climate entity.
- `max_electric_power` hides and refuses 1800 W until you change it. Check your fuse first.
- `start_energy` is the energy source selected when the add-on starts.
- Eco and high are fan modes for heating; levels 1–10 are for ventilation.
- Boost gives hot water priority: room heating pauses until the water reaches 58 °C, or for at
  most 40 minutes. Room heating then continues by itself, with hot water at 60 °C.
