"""Comando fisso per le voci locali Windows Speech (OneCore)."""
from __future__ import annotations

from base64 import b64encode
import os
from pathlib import Path
import sys

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::InputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$synth = $null
$stream = $null
$audio = $null
$player = $null
$memory = $null
try {
    $request = [Console]::In.ReadLine() | ConvertFrom-Json
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $type = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
    $voices = @($type::AllVoices | Where-Object Language -like 'it-*')
    if ($request.mode -eq 'voices') {
        $catalog = @($voices | ForEach-Object { @{id=$_.Id; name=$_.DisplayName} })
        [Console]::WriteLine((@{voices=$catalog} | ConvertTo-Json -Compress))
        exit 0
    }
    if ($voices.Count -eq 0) { throw 'Installa una voce italiana nelle Impostazioni di Windows.' }
    $synth = New-Object $type.FullName
    $voice = if ($request.voice) { $voices | Where-Object Id -eq $request.voice | Select-Object -First 1 }
             else { $voices[0] }
    if ($null -eq $voice) { throw 'La voce italiana selezionata non è disponibile.' }
    $synth.Voice = $voice
    $synth.Options.AudioVolume = [Math]::Max(0.0, [Math]::Min(1.0, [double]$request.volume / 100))
    $synth.Options.SpeakingRate = [Math]::Pow(1.13, [int]$request.rate)
    $operation = $synth.SynthesizeTextToStreamAsync([string]$request.text)
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Length -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    $streamType = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
    $task = $asTask.MakeGenericMethod($streamType).Invoke($null, @($operation))
    $stream = $task.GetAwaiter().GetResult()
    $audio = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
    if ($request.mode -eq 'sample') {
        $memory = New-Object System.IO.MemoryStream
        $audio.CopyTo($memory)
        [Console]::WriteLine((@{wav=[Convert]::ToBase64String($memory.ToArray())} | ConvertTo-Json -Compress))
    } else {
        $player = [System.Media.SoundPlayer]::new($audio)
        $player.PlaySync()
        [Console]::WriteLine('{"spoken":true}')
    }
} catch {
    [Console]::WriteLine((@{error=$_.Exception.Message} | ConvertTo-Json -Compress))
    exit 1
} finally {
    if ($null -ne $player) { $player.Dispose() }
    if ($null -ne $memory) { $memory.Dispose() }
    if ($null -ne $audio) { $audio.Dispose() }
    if ($null -ne $stream) { $stream.Dispose() }
    if ($null -ne $synth) { $synth.Dispose() }
}
"""


def windows_speech_command() -> tuple[str, list[str]]:
    if sys.platform != "win32":
        raise OSError("La sintesi vocale di questa anteprima è disponibile su Windows.")
    root = Path(os.environ.get("SystemRoot", "C:/Windows"))
    executable = root / "System32/WindowsPowerShell/v1.0/powershell.exe"
    if not executable.is_file():
        raise OSError("Windows PowerShell non è disponibile per la sintesi locale.")
    encoded = b64encode(SCRIPT.encode("utf-16-le")).decode("ascii")
    return str(executable), ["-NoLogo", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
                             "-STA", "-EncodedCommand", encoded]
