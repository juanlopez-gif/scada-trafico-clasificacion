# Consola del Alvik por USB (firmware alvik/alvik_line_stop).
#
# Modo interactivo (por defecto): las teclas se mandan al Alvik y se muestran sus respuestas.
#   g = avanzar siguiendo la linea (para solo en AZUL, si pierde la linea o si lo levantan)
#   s = parar   r = lectura de sensores   m = lecturas continuas   + / - = velocidad   ? = ayuda
#   q = salir de la consola (antes manda s: el Alvik queda parado)
# Modo de una orden: .\alvik.ps1 -Send r -Seconds 2   (manda las letras y muestra lo que responde durante N s)
param([string]$Port = 'COM10', [string]$Send, [double]$Seconds = 2)

$sp = New-Object System.IO.Ports.SerialPort $Port, 115200, 'None', 8, 'One'
# OJO: el nucleo ESP32 (USBCDC.cpp) reinicia la placa en MODO DE CARGA si ve la secuencia de lineas
#   (DTR0,RTS1) -> (DTR1,RTS1) -> (DTR1,RTS0) -> (DTR0,RTS0), la misma que usa esptool.
# Abriendo con DTR y RTS activos y bajando primero DTR al cerrar, esa secuencia no se produce.
$sp.DtrEnable = $true; $sp.RtsEnable = $true; $sp.ReadTimeout = 100
$sp.Open()

function Show-Incoming {
    if ($sp.BytesToRead -gt 0) {
        $txt = $sp.ReadExisting()
        foreach ($line in ($txt -split "`r?`n")) {
            if ($line.Trim()) { "{0}  {1}" -f (Get-Date -Format 'HH:mm:ss.f'), $line.TrimEnd() }
        }
    }
}

try {
    if ($Send) {
        Start-Sleep -Milliseconds 300
        Show-Incoming
        $sp.Write($Send)
        $end = (Get-Date).AddSeconds($Seconds)
        while ((Get-Date) -lt $end) { Show-Incoming; Start-Sleep -Milliseconds 50 }
    } else {
        'Consola Alvik: g=avanzar  s=parar  r=lectura  m=continuo  +/-=velocidad  ?=ayuda  q=salir'
        $sp.Write('?')
        while ($true) {
            Show-Incoming
            if ([Console]::KeyAvailable) {
                $k = [Console]::ReadKey($true).KeyChar
                if ($k -eq 'q') { break }
                $sp.Write([string]$k)
            }
            Start-Sleep -Milliseconds 30
        }
    }
} finally {
    if ($sp.IsOpen) {
        if (-not $Send -or $Send -match 'g') { $sp.Write('s'); Start-Sleep -Milliseconds 200; Show-Incoming }
        $sp.DtrEnable = $false      # primero DTR (con RTS aun activo): rompe la secuencia de reinicio
        Start-Sleep -Milliseconds 50
        $sp.Close()
    }
}
