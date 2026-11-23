# Recogida coordinada desde el PC: el brazo se mueve por SSH (~/scada/arm_move.py en la Pi)
# y el vacio lo controla el Arduino por USB (COM8).
# Secuencia: home -> aproximacion -> pick -> PICK (vacio) -> espera -> aproximacion -> home -> RELEASE.
# Si un tramo del brazo falla (arm_move.py sale con codigo distinto de 0), se para ahi.
# Pase lo que pase, al final manda 'o' (bomba apagada).
# Uso: .\pick_pc.ps1 [-Port COM8] [-Suction 1.5] [-DryRun]
param([string]$Port = 'COM8', [double]$Suction = 1.5, [switch]$DryRun)

$Key = "$env:USERPROFILE\.ssh\mycobot_ed25519"
$PiHost = 'pi@fe80::dd9d:a398:6441:a5f8%7'

function Read-Lines($sp, [double]$secs) {
    $out = @(); $end = (Get-Date).AddSeconds($secs)
    while ((Get-Date) -lt $end) {
        if ($sp.BytesToRead -gt 0) { $out += ($sp.ReadExisting() -split "`r?`n" | Where-Object { $_.Trim() }) }
        Start-Sleep -Milliseconds 50
    }
    return $out
}

function Send-Vacuum($sp, [string]$c, [string]$expected) {
    $sp.DiscardInBuffer(); $sp.Write($c)
    $r = Read-Lines $sp 1.0
    $ok = [bool]($r | Where-Object { $_.Trim().ToUpper() -eq $expected })
    "{0}  vacio >> '{1}'  << {2}  {3}" -f (Get-Date -Format 'HH:mm:ss'), $c, ($r -join ' | '), ($(if ($ok) { 'OK' } else { 'FALLO' }))
    if (-not $ok) { throw "El Arduino no respondio $expected" }
}

function Move-Arm([string]$poses) {
    $extra = if ($DryRun) { ' --dry-run' } else { '' }
    "{0}  brazo: {1}{2}" -f (Get-Date -Format 'HH:mm:ss'), $poses, $extra
    ssh -t -i $Key $PiHost "cd ~/scada && python3 -u arm_move.py $poses$extra"
    if ($LASTEXITCODE -ne 0) { throw "arm_move.py termino con codigo $LASTEXITCODE" }
}

$t0 = Get-Date
$sp = New-Object System.IO.Ports.SerialPort $Port, 9600, 'None', 8, 'One'
$sp.DtrEnable = $true; $sp.ReadTimeout = 200
$sp.Open()
try {
    Start-Sleep -Seconds 1
    Send-Vacuum $sp 'o' 'OFF'
    Move-Arm 'home:15 pick_approach:15 pick:10'
    if (-not $DryRun) { Send-Vacuum $sp 'p' 'PICK'; Start-Sleep -Seconds $Suction }
    Move-Arm 'pick_approach:10 home:15'
    if (-not $DryRun) { Send-Vacuum $sp 'r' 'RELEASE' }
    "ciclo total {0:N1} s" -f ((Get-Date) - $t0).TotalSeconds
} catch {
    "ABORTADO: $_"
} finally {
    $sp.Write('o'); Start-Sleep -Milliseconds 200; $sp.Close()
    'Puerto cerrado (OFF enviado por seguridad).'
}
