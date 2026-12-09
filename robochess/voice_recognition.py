"""Processo locale push-to-talk. Conserva soltanto il PCM temporaneo in memoria."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from threading import Event, Thread
from time import monotonic

MODEL_FOLDER = "vosk-model-small-it-0.22"
MAX_RECORDING = 6


def model_path() -> Path:
    return Path(os.environ.get("ROBOCHESS_VOSK_IT", Path(".local") / "voice" / MODEL_FOLDER))


def _emit(message: dict) -> None:
    print(json.dumps(message, ensure_ascii=True), flush=True)


def _inputs(audio) -> list[tuple[int, str]]:
    devices = audio.query_devices()
    hosts = audio.query_hostapis()
    return [(index, f"{device['name']} · {hosts[device['hostapi']]['name']}")
            for index, device in enumerate(devices) if device["max_input_channels"] > 0]


def select_device(audio, name: str) -> int | None:
    if not name:
        return None
    matches = [index for index, description in _inputs(audio) if description == name]
    if len(matches) != 1:
        raise ValueError("Il microfono selezionato non è disponibile o non è univoco. Scegline un altro.")
    return matches[0]


def capture(audio, device: int | None, stop: Event, on_started) -> tuple[bytes, int]:
    if stop.is_set():
        return b"", 16000
    rate = int(audio.query_devices(device, "input")["default_samplerate"])
    if not 8000 <= rate <= 192000:
        raise ValueError("Frequenza del microfono non supportata.")
    chunks = bytearray()
    max_bytes = MAX_RECORDING * rate * 2
    overflow = Event()

    def receive(indata, _frames, _time, status):
        if status.input_overflow:
            overflow.set()
        if not stop.is_set():
            remaining = max_bytes - len(chunks)
            chunks.extend(bytes(indata)[:remaining])

    with audio.RawInputStream(device=device, channels=1, dtype="int16", samplerate=rate, callback=receive):
        deadline = monotonic() + MAX_RECORDING
        on_started()
        stop.wait(max(0, deadline - monotonic()))
        stop.set()
    if overflow.is_set():
        raise ValueError("L’audio è incompleto. Ripeti il comando.")
    return bytes(chunks), rate


def decode(vosk, model, pcm: bytes, rate: int) -> tuple[str, list[float]]:
    if len(pcm) < rate // 2:
        return "", []
    recognizer = vosk.KaldiRecognizer(model, rate)
    recognizer.SetWords(True)
    segments = []
    for offset in range(0, len(pcm), 8000):
        if recognizer.AcceptWaveform(pcm[offset:offset+8000]):
            segments.append(json.loads(recognizer.Result()))
    segments.append(json.loads(recognizer.FinalResult()))
    transcript = " ".join(segment["text"] for segment in segments if segment.get("text"))
    confidence = [word.get("conf", 0) for segment in segments for word in segment.get("result", ())]
    return transcript, confidence


def _stop_on_release(stop: Event):
    try:
        os.read(sys.stdin.fileno(), 1)
    finally:
        stop.set()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        import sounddevice as audio
        if argv == ["devices"]:
            _emit({"devices": sorted({name for _, name in _inputs(audio)})})
            return 0
        if len(argv) != 3 or argv[0] != "listen":
            raise ValueError("Richiesta audio non valida.")
        directory = Path(argv[1])
        if not (directory / "am" / "final.mdl").is_file() or not (directory / "conf" / "model.conf").is_file():
            raise ValueError(f"Installa il modello italiano Vosk in {directory}.")
        import vosk
        vosk.SetLogLevel(-1)
        stop = Event()
        Thread(target=_stop_on_release, args=(stop,), daemon=True).start()
        pcm, rate = capture(audio, select_device(audio, argv[2]), stop, lambda: _emit({"listening": True}))
        _emit({"listening": False})
        if len(pcm) < rate // 2:
            _emit({"text": "", "confidence": []})
            return 0
        text, confidence = decode(vosk, vosk.Model(str(directory)), pcm, rate)
        _emit({"text": text, "confidence": confidence})
    except Exception as exc:
        if isinstance(exc, ImportError):
            _emit({"error": "Installa i componenti locali Vosk e sounddevice per i comandi vocali."})
        else:
            _emit({"error": f"Riconoscimento audio non disponibile. {exc}"})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
