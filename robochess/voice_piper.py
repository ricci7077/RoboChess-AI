"""Voce neurale locale Piper, eseguita in un processo separato.

Il processo legge una richiesta JSON da stdin e risponde con lo stesso protocollo
della sintesi Windows: ``{"spoken": true}``, ``{"wav": base64}`` oppure ``{"error": testo}``.
Il modello resta in ``.local/voice/piper``; nessun audio viene salvato su disco.
"""
from __future__ import annotations

from base64 import b64encode
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import re
import sys
import wave

PREFIX = "piper:"
DEFAULT_VOICE = "it_IT-paola-medium"
QUALITY = {"x_low": "qualità minima", "low": "qualità bassa", "medium": "qualità media", "high": "qualità alta"}
NAME = re.compile(r"^[a-z]{2}_[A-Z]{2}-[A-Za-z0-9_]+-[a-z_]+$")
SENTENCE_SILENCE = .22
MAX_TEXT = 2000


def voice_folder() -> Path:
    return Path(os.environ.get("ROBOCHESS_PIPER_DIR", Path(".local") / "voice" / "piper"))


def engine_installed() -> bool:
    return find_spec("piper_tts") is not None


def _label(name: str) -> str:
    _, speaker, quality = name.split("-", 2)
    return f"{speaker.replace('_', ' ').capitalize()} · voce neurale Piper, {QUALITY.get(quality, quality)}"


def piper_voices(folder: Path | None = None) -> list[tuple[str, str]]:
    """Voci italiane installate, con il modello e la configurazione entrambi presenti."""
    folder = voice_folder() if folder is None else folder
    if not engine_installed() or not folder.is_dir():
        return []
    voices = []
    for model in sorted(folder.glob("it_*.onnx")):
        name = model.name.removesuffix(".onnx")
        if NAME.match(name) and model.with_name(model.name + ".json").is_file():
            voices.append((PREFIX + name, _label(name)))
    # La voce consigliata, se presente, è la prima scelta automatica.
    voices.sort(key=lambda item: item[0] != PREFIX + DEFAULT_VOICE)
    return voices


def piper_command() -> tuple[str, list[str]]:
    return sys.executable, ["-m", "robochess.voice_piper"]


def length_scale(rate: int) -> float:
    """Stessa scala di velocità della sintesi Windows: ogni passo vale circa il 13 %."""
    return round(1.13 ** -max(-5, min(5, int(rate))), 4)


def prepare_text(text: str) -> str:
    """Punteggiatura adatta al fonemizzatore: apostrofi semplici e pause leggibili."""
    text = text.replace("’", "'").replace("→", " a ").replace("…", ".")
    text = re.sub(r"\s*[—–·]\s*", ", ", text)
    return re.sub(r"\s+", " ", text).strip()[:MAX_TEXT]


def _model(voice: str, folder: Path) -> Path:
    available = dict(piper_voices(folder))
    if not voice:
        if not available:
            raise ValueError("Nessuna voce Piper italiana installata.")
        voice = next(iter(available))
    if voice not in available:
        raise ValueError("La voce Piper selezionata non è disponibile.")
    return folder / f"{voice.removeprefix(PREFIX)}.onnx"


def synthesize(request: dict, folder: Path | None = None) -> bytes:
    from piper_tts import PiperVoice, SynthesisConfig

    folder = voice_folder() if folder is None else folder
    text = prepare_text(str(request.get("text", "")))
    if not text:
        raise ValueError("Testo da pronunciare vuoto.")
    voice = PiperVoice.load(_model(str(request.get("voice", "")), folder))
    volume = max(0., min(1., float(request.get("volume", 75)) / 100))
    config = SynthesisConfig(length_scale=length_scale(request.get("rate", 0)), volume=volume,
                             sentence_silence=SENTENCE_SILENCE)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        voice.synthesize_wav(text, output, syn_config=config)
    return buffer.getvalue()


def play(data: bytes):
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(data, winsound.SND_MEMORY)
        return
    import numpy as np
    import sounddevice
    with wave.open(io.BytesIO(data), "rb") as audio:
        frames = np.frombuffer(audio.readframes(audio.getnframes()), dtype=np.int16)
        sounddevice.play(frames, audio.getframerate(), blocking=True)


def _emit(message: dict):
    print(json.dumps(message, ensure_ascii=True), flush=True)


def main() -> int:
    try:
        request = json.loads(sys.stdin.readline())
        if not isinstance(request, dict):
            raise ValueError("Richiesta vocale non valida.")
        if request.get("mode") == "voices":
            _emit({"voices": [{"id": key, "name": name} for key, name in piper_voices()]})
            return 0
        data = synthesize(request)
        if request.get("mode") == "sample":
            _emit({"wav": b64encode(data).decode("ascii")})
        else:
            play(data)
            _emit({"spoken": True})
        return 0
    except Exception as exc:  # Il messaggio torna all'interfaccia, il processo non resta appeso.
        _emit({"error": f"Voce Piper non disponibile: {exc}"})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
