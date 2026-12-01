# Line controller (Arduino UNO R4 WiFi)

`line_controller/line_controller.ino` runs the gate, the two IR sensors, the traffic light, the "part loaded" button and
the vacuum of the robot. The board is connected to the PC by USB (COM8, 9600 baud). The loop has no blocking waits, so
the gate and the vacuum work at the same time.

![Wiring](../docs/report/img/wiring_line_controller_en.png)

| Element | Pin | Wiring |
|---|---|---|
| Vacuum pump / air valve | D9 / D10 | through two P30N06LE MOSFETs (1 kΩ gate resistor, 10 kΩ pull-down, 1N4001 flyback diode) |
| Servo SG90 (gate) | D3 | yellow to D3, red to the external 4.8 V battery pack, brown to the common GND |
| IR-A E18-D80NK (M2 side) | D4 | black to D4, brown to the Arduino 5 V, blue to GND |
| IR-B E18-D80NK (M3 side) | D5 | black to D5, brown to the Arduino 5 V, blue to GND |
| Traffic light red / yellow / green | D6 / D7 / D8 | each LED with a 220 Ω resistor to GND |
| "Part loaded" button | D2 | to GND (internal pull-up) |

The IR sensors are powered from the Arduino 5 V: on the external supply they picked up the noise of the pump and the
servo and once opened the gate by themselves.

## Flashing

```powershell
arduino-cli compile --upload -p COM8 --fqbn arduino:renesas_uno:unor4wifi arduino\line_controller
```

Only one program can open the serial port at a time (close the test console or the IDE serial monitor first).

## Serial protocol

Commands from the PC:

| Command | Effect |
|---|---|
| `p` | PICK: close the valve and start the pump (single letter, no newline) |
| `r` | RELEASE: stop the pump and open the valve to drop the part |
| `o` | OFF: everything off |
| `STATUS` | state of the gate, IR sensors, light, pump, valve, glitch counters and loop rate |
| `BOPEN` / `BCLOSE` | open / close the gate (maintenance) |
| `ANGLES <closed> <open>` | change the gate angles (only with the gate closed; not saved) |
| `BLINK ON` / `BLINK OFF` | "no part" alarm: the three LEDs blink together |
| `ZERO` | reset the glitch counters |

Events sent to the PC: `READY`, `IR A 1/0`, `IR B 1/0`, `BARRIER OPENING by=A|B|CMD`, `BARRIER OPEN angle=90`,
`BARRIER CLOSING by=...`, `BARRIER CLOSED angle=0`, `BARRIER REOPEN`, `BUTTON PIECE`, `LIGHT R|Y|G|BLINK`,
`PICK`, `RELEASE`, `OFF`.

## Gate logic (inside the Arduino)

- Gate closed and one IR detects the AGV → the gate opens (yellow light); the IR on the other side will close it.
- The gate counts as open (green light) when the commanded angle reaches 90°.
- The gate starts closing 1 s after the IR on the other side detects the AGV (yellow, then red when closed).
- If the opening-side IR detects something while the gate is closing, the gate opens again.
- IR inputs are debounced; short pulses rejected by the debounce are counted in `glitch_a` / `glitch_b`.

## Test tools (PowerShell)

- `tools\line_console.ps1 [-Port COM8]`: interactive console with colored events and a log file. Sends `o` on exit.
- `tools\pick_pc.ps1 [-Suction 1.5] [-DryRun]`: pick and place test that moves the arm over SSH and drives the vacuum
  through this board, without the AGV.
