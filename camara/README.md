# Camera at the M4 station

A USB camera (NexiGo HFR) connected to the PC looks at the M4 station and decides whether the part on top of the Alvik
is **red** (blue bin) or **green** (yellow bin). On this PC the camera is index **1** (index 0 is the laptop webcam).
It needs OpenCV and NumPy.

## 1. Draw the ROI (every time the camera moves)

With the Alvik stopped at M4 and a part on top of it:

```powershell
python camara/roi_tool.py
```

- Left click: 4 points around the part (polygon). Right click or `u`: remove the last point. `r`: remove all.
- The live detection is shown on screen (`color: red/green/none` and the % of the ROI with each color). `d` turns it on/off.
- `s` saves the ROI to `camara/camara.json` (and a reference image in `camara/capturas/`). `q` quits.
- Keep the table wood and the bins out of the ROI.

## 2. Use it in the cycle

```powershell
python orquestador/recorrido.py --pick --camara
```

When the Alvik arrives at M4, the camera reads the ROI until 5 frames in a row give the same color (at most 8 s), and
only then the pick is ordered with that color. If it sees neither red nor green, the HMI shows a "no part" alarm, there
is no pick, the three LEDs blink until the next cycle and the Alvik returns to M1. If the operator declared the color at
the start, it is compared with the camera for the accuracy KPI. The image of every decision is saved in
`camara/capturas/` (not in the repository).

## Settings (`camara/camara.json`)

`camera_index`, `roi`, HSV ranges of each color (`colors`), `min_fraction` (minimum fraction of the ROI, 0.06), `frames`
(5) and `timeout_s` (8). With `--camara`, the HMI shows the live image with the ROI and the color read on each frame.
