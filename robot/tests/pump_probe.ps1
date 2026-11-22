# Lanza pump_probe.py en la Pi mostrando las fases en directo
Get-Content "$PSScriptRoot\pump_probe.py" | ssh -i "$env:USERPROFILE\.ssh\mycobot_ed25519" -o BatchMode=yes pi@fe80::dd9d:a398:6441:a5f8%7 "python3 -u -"
