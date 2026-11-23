# Lanza las 4 pasadas de j4_tilt_test.py en la Pi: postura media y aproximacion, sin compensar y con compensacion.
# Cada pasada vuelve al cero al terminar. Se para si una pasada falla.
$Key = "$env:USERPROFILE\.ssh\mycobot_ed25519"
$PiHost = 'pi@fe80::dd9d:a398:6441:a5f8%7'
foreach ($run in @('mid raw', 'mid comp', 'approach raw', 'approach comp')) {
    "===== $run ====="
    ssh -t -i $Key $PiHost "cd ~/scada && python3 -u j4_tilt_test.py $run"
    if ($LASTEXITCODE -ne 0) { "ABORTADO en '$run' (codigo $LASTEXITCODE)"; break }
}
'FIN de las pasadas de J4'
