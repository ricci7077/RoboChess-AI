import base64
import io
import json
from pathlib import Path
import wave

import pytest

from robochess import voice_piper
from robochess.voice_piper import DEFAULT_VOICE, PREFIX, length_scale, piper_voices, prepare_text

LOCAL_VOICES = Path(".local") / "voice" / "piper"


def test_text_is_prepared_for_the_phonemizer():
    assert prepare_text("  Era migliore l’alfiere — e2 → e4…  ") == "Era migliore l'alfiere, e2 a e4."
    assert prepare_text("Prima · dopo") == "Prima, dopo"
    assert len(prepare_text("a" * 5000)) == voice_piper.MAX_TEXT


def test_rate_matches_the_windows_scale_and_is_bounded():
    assert length_scale(0) == 1
    assert length_scale(2) < 1 < length_scale(-2)
    assert length_scale(9) == length_scale(5) and length_scale(-9) == length_scale(-5)


def test_only_complete_italian_models_are_listed_with_the_default_first(tmp_path, monkeypatch):
    monkeypatch.setattr(voice_piper, "engine_installed", lambda: True)
    for name in ("it_IT-aaa-low", DEFAULT_VOICE, "it_IT-zzz-high"):
        (tmp_path / f"{name}.onnx").write_bytes(b"")
        (tmp_path / f"{name}.onnx.json").write_text("{}")
    (tmp_path / "it_IT-senza-config-medium.onnx").write_bytes(b"")
    (tmp_path / "en_US-lessac-medium.onnx").write_bytes(b"")
    (tmp_path / "en_US-lessac-medium.onnx.json").write_text("{}")
    voices = piper_voices(tmp_path)
    assert [key for key, _ in voices] == [PREFIX + DEFAULT_VOICE, PREFIX + "it_IT-aaa-low", PREFIX + "it_IT-zzz-high"]
    assert voices[0][1] == "Paola · voce neurale Piper, qualità media"
    assert voice_piper._model("", tmp_path).name == f"{DEFAULT_VOICE}.onnx"
    for unknown in (PREFIX + "../../segreto", PREFIX + "it_IT-senza-config-medium", "windows-id"):
        with pytest.raises(ValueError, match="non è disponibile"):
            voice_piper._model(unknown, tmp_path)
    monkeypatch.setattr(voice_piper, "engine_installed", lambda: False)
    assert piper_voices(tmp_path) == []
    assert piper_voices(tmp_path / "assente") == []


def _run_main(monkeypatch, capsys, request: dict) -> tuple[int, dict]:
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(request) + "\n"))
    code = voice_piper.main()
    return code, json.loads(capsys.readouterr().out)


def test_worker_protocol_plays_samples_and_reports_errors(monkeypatch, capsys):
    played, requests = [], []
    monkeypatch.setattr(voice_piper, "synthesize", lambda request: requests.append(request) or b"RIFF-finto")
    monkeypatch.setattr(voice_piper, "play", played.append)
    assert _run_main(monkeypatch, capsys, {"mode": "play", "text": "ciao"}) == (0, {"spoken": True})
    assert played == [b"RIFF-finto"] and requests[0]["text"] == "ciao"
    code, message = _run_main(monkeypatch, capsys, {"mode": "sample", "text": "ciao"})
    assert code == 0 and base64.b64decode(message["wav"]) == b"RIFF-finto" and len(played) == 1

    def broken(_request):
        raise ValueError("modello danneggiato")

    monkeypatch.setattr(voice_piper, "synthesize", broken)
    code, message = _run_main(monkeypatch, capsys, {"mode": "play", "text": "ciao"})
    assert code == 1 and message == {"error": "Voce Piper non disponibile: modello danneggiato"}
    monkeypatch.setattr("sys.stdin", io.StringIO("[1, 2]\n"))
    assert voice_piper.main() == 1 and "non valida" in capsys.readouterr().out


def test_actual_piper_synthesis_in_memory():
    pytest.importorskip("piper_tts")
    if not (LOCAL_VOICES / f"{DEFAULT_VOICE}.onnx").is_file():
        pytest.skip("Serve la voce Piper italiana locale in .local/voice/piper.")
    text = "Ti consiglio di spostare il cavallo da gi uno a effe tre. Leggero vantaggio del Bianco."
    durations = []
    for rate in (0, 3):
        data = voice_piper.synthesize({"text": text, "volume": 80, "rate": rate}, LOCAL_VOICES)
        with wave.open(io.BytesIO(data), "rb") as audio:
            assert audio.getnchannels() == 1 and audio.getsampwidth() == 2 and audio.getframerate() == 22050
            durations.append(audio.getnframes() / audio.getframerate())
    assert 3 < durations[0] < 12 and durations[1] < durations[0]


def test_voice_installer_verifies_hashes_offline(tmp_path, monkeypatch):
    import hashlib
    import importlib.util

    spec = importlib.util.spec_from_file_location("piper_voice_script", Path("scripts") / "piper_voice.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    payloads = {"voce.onnx": b"modello", "voce.onnx.json": b"{}"}
    monkeypatch.setattr(script, "FILES", {name: (len(data), hashlib.sha256(data).hexdigest())
                                          for name, data in payloads.items()})
    served = []

    def opener(url):
        name = url.removeprefix(script.BASE).removesuffix("?download=true")
        served.append(name)
        return io.BytesIO(payloads[name])

    assert script.install(tmp_path, opener) == ["voce.onnx: scaricato e verificato",
                                                "voce.onnx.json: scaricato e verificato"]
    assert script.install(tmp_path, opener)[0] == "voce.onnx: già presente e verificato" and len(served) == 2
    (tmp_path / "voce.onnx").unlink()
    payloads["voce.onnx"] = b"manomesso"
    with pytest.raises(ValueError, match="SHA-256"):
        script.install(tmp_path, opener)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["voce.onnx.json"]
