# Recogida coordinada desde el PC (v2): el brazo se controla con UNA sola sesion SSH
# (~/scada/arm_server.py en la Pi, ordenes por stdin) y el vacio con el Arduino por USB (COM8).
# Secuencia: home -> aproximacion -> pick -> PICK (vacio) -> espera -> aproximacion -> home -> RELEASE.
# v1 abria una sesion SSH por tramo (~4.5 s perdidos por ciclo).
# Si un tramo del brazo falla (ERR del servidor), se para ahi. Pase lo que pase, al final manda 'o' (bomba apagada).
# Uso: .\pick_pc.ps1 [-Port COM8] [-Suction 1.5] [-Cycles 1] [-Gap 0] [-DryRun]
#   -Gap: segundos de pausa entre ciclos (para recolocar la pieza)
param([string]$Port = 'COM8', [double]$Suction = 1.5, [int]$Cycles = 1, [int]$Gap = 0, [switch]$DryRun)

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
    for ($i = 1; $i -le $Cycles; $i++) {
        "--- ciclo $i de $Cycles ---"
        $t0 = Get-Date
        if ($DryRun) {
            Send-Arm $proc 'angles'
        } else {
            Send-Arm $proc 'move home:15 pick_approach_hi:15 pick:10:c'   # aproximacion con J4 alto + bajada compensada
            Send-Vacuum $sp 'p' 'PICK'; Start-Sleep -Seconds $Suction
            Send-Arm $proc 'move pick_approach:10 home:15'
            Send-Vacuum $sp 'r' 'RELEASE'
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
