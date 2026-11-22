# Lanza el modo enseñanza (~/scada/teach.py en la Pi) mostrando los ángulos en directo.
# Se ejecuta con terminal remota (-t) para que Ctrl-C llegue a la Pi y los servos recuperen la fuerza.
param([int]$Segundos = 60)
ssh -t -i "$env:USERPROFILE\.ssh\mycobot_ed25519" pi@fe80::dd9d:a398:6441:a5f8%7 "python3 -u ~/scada/teach.py $Segundos"
