# Protocol notes

LIN at 9600 baud. Data bytes are little endian. Frames `0x20`–`0x22` use the enhanced checksum,
`0x3C` and `0x3D` the classic one.

| ID (on the wire) | Direction | Content |
|---|---|---|
| `0x20` (`20`) | to heater | Settings |
| `0x21` (`61`) | from heater | Room and water temperature |
| `0x22` (`E2`) | from heater | Byte 0: voltage × 10. Byte 1, bit 5: 230 V present |
| `0x3C` (`3C`) | to heater | Diagnostic request |
| `0x3D` (`7D`) | from heater | Diagnostic response |

## Settings, `0x20`

| Bytes | Content |
|---|---|
| 0–2 | Room (low 12 bits) and water target (high 12 bits), in 0.1 K with 273 as 0 °C. `AAA` is off |
| 3 | `FA` fuel or mix, `00` electric |
| 4 | `00` fuel only, `09` 900 W, `12` 1800 W |
| 5 | High nibble: fan, `0` off, `1`–`A` level, `B` eco, `D` high. Low nibble: `1` fuel, `2` electric, `3` mix |
| 6–7 | `E0 0F` |

Boost is a function of the panel, not of the heater: hot water with room heating off, for at most
40 minutes.

## Starting the heater

1. Send a break and wait 1.2 seconds.
2. Identify the heater: `7F 06 B2 00 17 46 <id>`, and read `0x3D`. The first request is often
   left unanswered.
3. Start it: `01 06 B8 <id> 01 00 FF`, repeated in every cycle. `00` instead of `01` shuts it down.

`<id>` is `20 03` for diesel and `40 03` for gas.

`7F 06 B2 23 17 46 <id>` returns the current fault: severity, group and section. Group 5,
section 4 is fault 504.

### Recorded from a Combi D E

| Request | Response |
|---|---|
| Identify, `20 03` | `01 06 F2 17 46 20 03 2B` |
| Shut down | `01 06 F8 00 01 00 FF 05` |
| Start | `01 06 F8 01 02 00 FF 05` |
| Fault, none present | `01 06 F2 02 00 00 00 00` |

## What Trumanita does

Recorded by running its published ARM binary in an emulator:

- It always sends the start command with the gas ID, never reads the response, and never
  identifies the heater. On a diesel Combi this may be why a panel has to start it. A Combi D E
  does start without a panel when the diesel ID is used.
- It never sends the shut-down command.
- 5, 6, 7 and 8 °C are sent as 30.6, 31.6, 32.6 and 33.6 °C.
- For mix it sends `09` or `12` in byte 3, where the other projects use `FA`.

## Sources

[truma_inetx](https://github.com/mikooflo/truma_inetx),
[Truma CP+ simulator](https://github.com/Harry-58/Truma_CP-_Simulator),
[TruMinus](https://github.com/olivluca/TruMinus) and its
[issue 8](https://github.com/olivluca/TruMinus/issues/8). No code was copied from them.
