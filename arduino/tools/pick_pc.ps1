# Recogida coordinada desde el PC (v2): el brazo se controla con UNA sola sesion SSH
# (~/scada/arm_server.py en la Pi, ordenes por stdin) y el vacio con el Arduino por USB (COM8).
# Secuencia: home -> aproximacion -> pick -> PICK (vacio) -> espera -> aproximacion -> home -> RELEASE.
# v1 abria una sesion SSH por tramo (~4.5 s perdidos por ciclo).
# Si un tramo del brazo falla (ERR del servidor), se para ahi. Pase lo que pase, al final manda 'o' (bomba apagada).
# Uso: .\pick_pc.ps1 [-Port COM8] [-Suction 1.5] [-Cycles 1] [-Gap 0] [-DryRun]
#   -Gap: segundos de pausa entre ciclos (para recolocar la pieza)
#   -Colors red,green: un ciclo por color; deja la pieza en su contenedor (poses place_<color>_approach y place_<color>)
param([string]$Port = 'COM8', [double]$Suction = 1.5, [int]$Cycles = 1, [int]$Gap = 0, [string[]]$Colors, [double]$ReleaseWait = 1.0, [switch]$DryRun)

$Key = "$env:USERPROFILE\.ssh\mycobot_ed25519"
$PiHost = 'pi@fe80::dd9d:a398:6441:a5f8%7'

function Stamp { Get-Date -Format 'HH:mm:ss.f' }

function Read-Lines($sp, [double]$secs) {
    $out = @(); $end = (Get-Date).AddSeconds($secs)
    while ((Get-Date) -lt $end) {
        if ($sp.BytesToRead -gt 0) { $out += ($sp.ReadExisting() -split "`r?`n" | Where-Object { $_.Trim() }) }
        Start-Sleep -Milliseconds 20
    }
    return $out
}

function Send-Vacuum($sp, [string]$c, [string]$expected) {
    # espera solo hasta recibir la respuesta (maximo 1 s)
    $sp.DiscardInBuffer(); $sp.Write($c)
    $buf = ''; $end = (Get-Date).AddSeconds(1.0)
    while ((Get-Date) -lt $end -and $buf -notmatch "$expected\r?\n") {
        if ($sp.BytesToRead -gt 0) { $buf += $sp.ReadExisting() } else { Start-Sleep -Milliseconds 10 }
    }
    $ok = $buf -match "$expected\r?\n"
    "{0}  vacio >> '{1}'  << {2}  {3}" -f (Stamp), $c, $buf.Trim(), ($(if ($ok) { 'OK' } else { 'FALLO' }))
    if (-not $ok) { throw "El Arduino no respondio $expected" }
}

function Read-Arm($proc, [int]$timeoutMs = 30000) {
    $task = $proc.StandardOutput.ReadLineAsync()
    if (-not $task.Wait($timeoutMs)) { throw "el brazo no responde ($timeoutMs ms)" }
    if ($null -eq $task.Result) { throw 'la sesion SSH se cerro' }
    return $task.Result
}

function Send-Arm($proc, [string]$cmd) {
    "{0}  brazo >> {1}" -f (Stamp), $cmd
    # se escribe en el flujo de bytes para evitar el BOM UTF-8 que PowerShell 5.1 antepone
    $bytes = [System.Text.Encoding]::ASCII.GetBytes("$cmd`n")
    $proc.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length); $proc.StandardInput.BaseStream.Flush()
    while ($true) {
        $line = Read-Arm $proc
        "{0}  brazo << {1}" -f (Stamp), $line
        if ($line -eq 'OK') { return }
        if ($line.StartsWith('ERR')) { throw "brazo: $line" }
    }
}

$psi = New-Object System.Diagnostics.ProcessStartInfo 'ssh'
$psi.Arguments = "-T -o BatchMode=yes -i `"$Key`" $PiHost `"cd ~/scada && python3 -u arm_server.py`""
$psi.UseShellExecute = $false
$psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true
$sp = New-Object System.IO.Ports.SerialPort $Port, 9600, 'None', 8, 'One'
$sp.DtrEnable = $true; $sp.ReadTimeout = 200
$proc = $null
try {
    $sp.Open()
    $proc = [System.Diagnostics.Process]::Start($psi)
    "{0}  brazo << {1}" -f (Stamp), (Read-Arm $proc)   # READY
    Send-Vacuum $sp 'o' 'OFF'
    if ($Colors) { $Cycles = $Colors.Count }
    for ($i = 1; $i -le $Cycles; $i++) {
        $color = if ($Colors) { $Colors[$i - 1] } else { $null }
        "--- ciclo $i de $Cycles $(if ($color) { "($color)" }) ---"
        $t0 = Get-Date
        if ($DryRun) {
            Send-Arm $proc 'angles'
        } else {
            Send-Arm $proc 'move home:15 pick_approach_hi:15 pick:10'   # sobre el Alvik en M4: sin pick_approach ni compensacion de J4 (2026-11-29)
            Send-Vacuum $sp 'p' 'PICK'; Start-Sleep -Seconds $Suction
            if ($color) {
                # clasificacion: sube, va al contenedor de su color, suelta y vuelve al cero
                Send-Arm $proc "move pick_approach_hi:10 place_${color}_approach:15 place_${color}:10"
                Send-Vacuum $sp 'r' 'RELEASE'
                # el Arduino responde RELEASE antes de actuar (bomba OFF, 100 ms, valvula abierta 700 ms):
                # esperar a que se rompa el vacio antes de levantar, para no arrastrar la pieza
                Start-Sleep -Seconds $ReleaseWait
                Send-Arm $proc "move place_${color}_approach:10 home:15"
            } else {
                Send-Arm $proc 'move pick_approach_hi:10 home:15'
                Send-Vacuum $sp 'r' 'RELEASE'
            }
        }
        "ciclo $i  {0:N1} s" -f ((Get-Date) - $t0).TotalSeconds
        if ($i -lt $Cycles -and $Gap -gt 0) {
            "pausa de $Gap s para recolocar la pieza..."
            for ($s = $Gap; $s -gt 0; $s--) { "  $s..."; Start-Sleep -Seconds 1 }
        }
    }
} catch {
    "ABORTADO: $_"
} finally {
    if ($sp.IsOpen) { $sp.Write('o'); Start-Sleep -Milliseconds 200; $sp.Close() }
    'Puerto cerrado (OFF enviado por seguridad).'
    if ($proc -and -not $proc.HasExited) {
        try { $proc.StandardInput.WriteLine('quit'); $proc.StandardInput.Close() } catch {}
        if (-not $proc.WaitForExit(3000)) { $proc.Kill() }
    }
}
