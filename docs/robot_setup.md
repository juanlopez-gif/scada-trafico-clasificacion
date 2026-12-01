# myCobot 280 Pi: setup

## Network and access

- The arm's Raspberry Pi is connected to the PC with an Ethernet cable. The two IPv4 addresses are in different subnets
  (the Pi has an automatic 169.254.x.x address), so the PC reaches it through its **IPv6 link-local address**
  (`fe80::...%<interface>`; the interface number of the PC Ethernet adapter is shown by `Get-NetAdapter`).
- Access is by SSH with a dedicated key (`%USERPROFILE%\.ssh\mycobot_ed25519`, installed in `~/.ssh/authorized_keys` on
  the Pi), so no password is typed or stored. To revoke it, delete that line on the Pi.

```powershell
ssh -i $env:USERPROFILE\.ssh\mycobot_ed25519 pi@<ipv6-link-local-address>%<interface>
```

## Software on the Pi

- Raspbian 10 (buster), Python 3.7.3, pymycobot 2.5.3; the arm is on `/dev/ttyAMA0` at 1 Mbaud.
- Copy `robot/arm_server.py`, `robot/arm_move.py`, `robot/mycobot_comp.py`, `robot/teach_record.py` and
  `robot/poses.json` to `~/scada/` on the Pi.
- The Pi has no real-time clock and no internet, so its clock is wrong after every reboot. All timestamps are taken by the
  PC when it receives the data; the clock of the Pi is never used.

## How the PC drives the arm

The orchestrator opens **one SSH session** per run and starts `arm_server.py`, which reads one command per line
(`move pose:speed ...`, `angles`, `quit`) and answers `STEP`, `OK` or `ERR`. Keeping one session open saves about 2.3 s
per move compared with opening a new session for every move. The server checks the joint errors after every move and
stops if an error is too large.

## Teaching poses

```powershell
robot\teach_record.ps1 pick place_red place_green
```

The servos are released (hold the arm: it falls by its own weight), the arm is moved by hand and **space** records the
current pose with the next name. The recorded angles are copied to `robot/poses.json`.

## Known limitations of this arm

- **J4** stops 2–5° short of the target because of the weight of the wrist and a low position gain. `mycobot_comp.py`
  can correct it (approach from above + offset + one feedback correction, error ≤ 0.4° in tests). The pick pose was taught
  and is reached without compensation, which proved repeatable enough for the suction cup.
- **J6** has a broken encoder and is kept at 0°.
- Moves are kept at low speed (10–15) near the part.
