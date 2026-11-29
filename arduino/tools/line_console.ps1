# Consola del Arduino de la linea (line_controller.ino) para las pruebas de cableado.
# Muestra todo lo que manda el Arduino con la hora (IR, barrera, semaforo, pulsador, vacio) y deja escribir ordenes.
# Tambien lo guarda en arduino/logs/line_<fecha_hora>.log.
#
# Ordenes (escribe y pulsa ENTER):
#   p / r / o            vacio: PICK / RELEASE / OFF (se mandan como letra suelta, igual que antes)
#   STATUS               estado completo (incluye glitch_a / glitch_b: falsas detecciones descartadas)
#   BOPEN / BCLOSE       abrir / cerrar la barrera a mano
#   ANGLES <c> <a>       probar otros angulos de cerrada/abierta sin volver a subir el programa
#   ZERO                 contadores glitch a cero
#   ?                    ayuda del Arduino
#   q                    salir (antes manda 'o' para dejar la bomba apagada)
#
# Uso: .\line_console.ps1 [-Port COM8]
param([string]$Port = 'COM8')

$logDir = Join-Path (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)) 'logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$logPath = Join-Path $logDir ("line_{0}.log" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
$log = New-Object System.IO.StreamWriter($logPath, $false, (New-Object System.Text.UTF8Encoding($false)))

function Write-Log([string]$dir, [string]$text) {
    $line = '{0} {1} {2}' -f (Get-Date -Format 'HH:mm:ss.fff'), $dir, $text
    $color = 'Gray'
    if ($dir -eq '>>') { $color = 'Cyan' }
    elseif ($text -match '^BARRIER OPEN |^LIGHT G') { $color = 'Green' }
    elseif ($text -match '^BARRIER (OPENING|CLOSING|REOPEN)|^LIGHT Y') { $color = 'Yellow' }
    elseif ($text -match '^BARRIER CLOSED|^LIGHT R|^ERROR') { $color = 'Red' }
    elseif ($text -match '^IR |^BUTTON') { $color = 'White' }
    Write-Host $line -ForegroundColor $color
    $log.WriteLine($line); $log.Flush()
}

$sp = New-Object System.IO.Ports.SerialPort $Port, 9600, 'None', 8, 'One'
$sp.DtrEnable = $true; $sp.NewLine = "`n"; $sp.Encoding = [System.Text.Encoding]::ASCII
try { $sp.Open() } catch { Write-Host "No se pudo abrir $Port ($($_.Exception.Message)). Esta conectado? Lo usa otro programa (monitor serie del IDE)?" -ForegroundColor Red; $log.Close(); Remove-Item $logPath; exit 1 }

Write-Host "Conectado a $Port. Registro: $logPath" -ForegroundColor Cyan
Write-Host "Ordenes: p r o | STATUS BOPEN BCLOSE ANGLES <c> <a> ZERO ? | q = salir" -ForegroundColor Cyan

$rx = ''; $typed = ''
try {
    while ($true) {
        if ($sp.BytesToRead -gt 0) {
            $rx += $sp.ReadExisting()
            while ($rx.Contains("`n")) {
                $i = $rx.IndexOf("`n"); $l = $rx.Substring(0, $i).Trim(); $rx = $rx.Substring($i + 1)
                if ($l) {
                    if ($typed) { Write-Host '' }                     # no mezclar con lo que se esta escribiendo
                    Write-Log '<<' $l
                    if ($typed) { Write-Host -NoNewline "> $typed" }
                }
            }
        }
        while ([Console]::KeyAvailable) {
            $k = [Console]::ReadKey($true)
            if ($k.Key -eq 'Enter') {
                Write-Host ''
                $cmd = $typed.Trim(); $typed = ''
                if ($cmd -eq '') { continue }
                if ($cmd -eq 'q') { throw 'SALIR' }
                if ($cmd -in @('p', 'r', 'o')) { $sp.Write($cmd) } else { $sp.Write($cmd + "`n") }
                Write-Log '>>' $cmd
            } elseif ($k.Key -eq 'Backspace') {
                if ($typed.Length -gt 0) { $typed = $typed.Substring(0, $typed.Length - 1); Write-Host -NoNewline "`b `b" }
            } elseif ($k.KeyChar -ge ' ' -and [int]$k.KeyChar -lt 127) {
                if ($typed -eq '') { Write-Host -NoNewline '> ' }
                $typed += $k.KeyChar; Write-Host -NoNewline $k.KeyChar
            }
        }
        Start-Sleep -Milliseconds 20
    }
} catch {
    if ($_.Exception.Message -ne 'SALIR') { Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red }
} finally {
    if ($sp.IsOpen) { $sp.Write('o'); Start-Sleep -Milliseconds 200; $sp.Close() }
    $log.Close()
    Write-Host "Puerto cerrado (OFF enviado por seguridad). Registro: $logPath" -ForegroundColor Cyan
}
