# Lanza ~/scada/teach_record.py en la Pi con terminal remota (-t) para que lleguen las teclas.
# ESPACIO graba la posicion, u borra la ultima, q termina. Uso: .\teach_record.ps1 nombre1 nombre2 ...
$names = $args -join ' '
ssh -t -i "$env:USERPROFILE\.ssh\mycobot_ed25519" pi@fe80::dd9d:a398:6441:a5f8%7 "python3 -u ~/scada/teach_record.py $names"
