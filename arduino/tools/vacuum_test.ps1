# Prueba del Arduino de vacio desde el PC (sin ROS ni Python).
# Abre el puerto, muestra el mensaje de arranque y manda p (PICK) -> espera -> r (RELEASE) -> o (OFF).
# Pase lo que pase, al final manda 'o' para dejar la bomba apagada.
# Uso: .\vacuum_test.ps1 [-Port COM8] [-Hold 5]
param([string]$Port = 'COM8', [double]$Hold = 5)

function Read-Lines($sp, [double]$secs) {
    $out = @(); $end = (Get-Date).AddSeconds($secs)
    while ((Get-Date) -lt $end) {
        if ($sp.BytesToRead -gt 0) { $out += ($sp.ReadExisting() -split "`r?`n" | Where-Object { $_.Trim() }) }
        Start-Sleep -Milliseconds 50
    }
    return $out
}

function Send-Cmd($sp, [string]$c, [string]$expected) {
    $sp.DiscardInBuffer(); $sp.Write($c)
    $r = Read-Lines $sp 1.0
    $ok = $r | Where-Object { $_.Trim().ToUpper() -eq $expected }
    "{0}  >> '{1}'  << {2}  {3}" -f (Get-Date -Format 'HH:mm:ss'), $c, ($r -join ' | '), ($(if ($ok) { 'OK' } else { 'FALLO' }))
}

$sp = New-Object System.IO.Ports.SerialPort $Port, 9600, 'None', 8, 'One'
$sp.DtrEnable = $true; $sp.ReadTimeout = 200
$sp.Open()
try {
    Start-Sleep -Seconds 2
    "arranque: " + ((Read-Lines $sp 1.0) -join ' | ')
    Send-Cmd $sp 'p' 'PICK'
    "bomba ENCENDIDA $Hold s (tapa la ventosa con el dedo)"
    Start-Sleep -Seconds $Hold
    Send-Cmd $sp 'r' 'RELEASE'
    Send-Cmd $sp 'o' 'OFF'
} finally {
    $sp.Write('o'); Start-Sleep -Milliseconds 200; $sp.Close()
    'Puerto cerrado (OFF enviado por seguridad).'
}
