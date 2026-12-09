import base64
import io
import json
import re
import subprocess
import sys
from threading import Event
from types import SimpleNamespace
import wave

import chess
import chess.engine as uci
import pytest

from robochess.coach import Analysis, Candidate
from robochess.game import Game
from robochess.voice import (
    COMMANDS, VoiceSettings, coach_speech, spoken_move, spoken_score, turn_text, voice_intent,
)
from robochess.voice_recognition import MAX_RECORDING, capture, decode, model_path, select_device
from robochess.voice_windows import windows_speech_command


def opening(*moves):
    board = chess.Board()
    for san in moves:
        board.push_san(san)
    return board


def test_speaks_piece_and_both_squares_without_san_or_uci():
    board = opening("e4")
    move = board.parse_san("Nf6")
    assert spoken_move(board, move) == "Il Nero sposta il cavallo da gi otto a effe sei."
    assert spoken_move(board, move, engine=True) == "Stockfish, con il Nero, sposta il cavallo da gi otto a effe sei."
    with pytest.raises(ValueError, match="legale"):
        spoken_move(board, chess.Move.from_uci("g8g4"))


@pytest.mark.parametrize(("fen", "uci_move", "expected"), [
    ("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", "cattura il pedone in di cinque"),
    ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", "pedone en passant, da e cinque a di sei"),
    ("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "e1g1", "arrocco corto"),
    ("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "e1c1", "arrocco lungo"),
    ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", "Promozione a donna. Scacco."),
])
def test_spoken_special_moves(fen, uci_move, expected):
    assert expected in spoken_move(chess.Board(fen), chess.Move.from_uci(uci_move))


def test_checkmate_and_draw_use_chess_state():
    board = opening("f3", "e5", "g4")
    move = board.parse_san("Qh4#")
    assert spoken_move(board, move).endswith("Scacco matto.")
    board.push(move)
    assert turn_text(Game(board)) == "Vince il Nero per scacco matto."
    assert turn_text(Game(chess.Board("8/8/8/8/8/4k3/8/4K3 w - - 0 1"))) == "Partita patta."
    assert spoken_score(uci.Cp(-31)) == "meno mezzo pedone"
    assert spoken_score(uci.Cp(160)) == "più un pedone e mezzo"
    assert spoken_score(uci.Cp(9)) == "parità"
    assert spoken_score(uci.Mate(-2)) == "matto avversario in 2 mosse"


@pytest.mark.parametrize(("text", "intent"), COMMANDS.items())
def test_exact_intent_allowlist(text, intent):
    assert voice_intent(text.capitalize() + "?", [.96] * len(text.split())) == intent


@pytest.mark.parametrize(("text", "confidence"), [
    ("a chi tocca", [1., .7, 1.]), ("suggerimento", []), ("suggerimento", [float("nan")]),
    ("accendi il robot", [1.] * 3), ("vai in home", [1.] * 3), ("e due e quattro", [1.] * 4),
    ("attiva allenatore e muovi e quattro", [1.] * 6), ("non attiva allenatore", [1.] * 3),
    ("cerca il suggerimento", [1.] * 3), ("", []),
])
def test_uncertain_or_unauthorized_speech_never_executes(text, confidence):
    assert voice_intent(text, confidence) is None


def test_spoken_coach_hint_uses_the_same_result_and_help_level():
    board = opening("e4", "e5")
    move = board.parse_san("Nf3")
    analysis = Analysis(board.turn, (Candidate((move, chess.Move.from_uci("b8c6")), uci.Cp(42), 12),))
    job = SimpleNamespace(board=board, action="hint", level=1, variations=True)
    clue = coach_speech(job, analysis)
    assert "sviluppo" in clue and "cavallo" not in clue and "effe tre" not in clue
    job.level = 2
    assert coach_speech(job, analysis).startswith("Prova a muovere il cavallo in gi uno.")
    job.level = 3
    full = coach_speech(job, analysis)
    assert full.startswith("Ti consiglio di spostare il cavallo da gi uno a effe tre.")
    assert "Leggero vantaggio del Bianco, circa mezzo pedone." in full and "Perché: sviluppa il cavallo" in full
    assert "centipawn" not in full and "Cf3" not in full and "g1f3" not in full and " f3" not in full


def test_spoken_training_review_names_the_better_move_and_the_reply():
    from robochess.coach import Grade, MoveReview
    from robochess.coach_explain import explain_move

    before = opening("e4", "e5")
    best, played = before.parse_san("Nf3"), before.parse_san("Qh5")
    analysis = Analysis(before.turn, (Candidate((best,), uci.Cp(40), 14),))
    review = MoveReview(played, analysis, uci.Cp(-130), 14, Grade("Errore", "Perdita stimata di 170 cp."),
                        explain_move(before, played), (chess.Move.from_uci("g8f6"), chess.Move.from_uci("h5e5")))
    after = before.copy()
    after.push(played)
    spoken = coach_speech(SimpleNamespace(board=after, action="auto", level=3, variations=False), review)
    assert spoken.startswith("Il Bianco sposta la donna da di uno a acca cinque. Errore.")
    assert "Vantaggio chiaro del Nero, circa un pedone e mezzo." in spoken
    assert "Era migliore il cavallo da gi uno a effe tre." in spoken
    assert "Ora l’avversario può rispondere con il cavallo da gi otto a effe sei." in spoken
    assert not re.search(r"\b[a-h][1-8]\b", spoken) and "Cf3" not in spoken


def test_settings_are_backward_compatible_and_validate_ranges():
    assert not VoiceSettings.restore(None).enabled
    settings = VoiceSettings.restore({"enabled": "true", "volume": 120, "rate": -7, "voice": "it-ID"})
    assert not settings.enabled and settings.volume == 100 and settings.rate == -5 and settings.voice == "it-ID"


class FakeAudio:
    def __init__(self):
        self.closed = False
        self.opened = False

    def query_devices(self, index=None, kind=None):
        if kind == "input":
            return {"default_samplerate": 16000}
        return [{"name": "Microfono", "hostapi": 0, "max_input_channels": 1},
                {"name": "Altoparlante", "hostapi": 0, "max_input_channels": 0}]

    def query_hostapis(self):
        return [{"name": "Prova"}]

    def RawInputStream(self, **params):
        outer = self

        class Stream:
            def __enter__(self):
                outer.opened = True
                assert params["channels"] == 1 and params["dtype"] == "int16"
                params["callback"](b"\x00" * (32000 * (MAX_RECORDING + 1)), 0, None,
                                   SimpleNamespace(input_overflow=False))

            def __exit__(self, *_):
                outer.closed = True

        return Stream()


def test_push_to_talk_capture_is_bounded_and_closes_the_stream():
    audio = FakeAudio()
    stop = Event()
    assert select_device(audio, "Microfono · Prova") == 0
    with pytest.raises(ValueError, match="disponibile"):
        select_device(audio, "Microfono rimosso")
    pcm, rate = capture(audio, 0, stop, stop.set)
    assert audio.closed and len(pcm) == MAX_RECORDING * rate * 2
    untouched = FakeAudio()
    assert capture(untouched, 0, stop, lambda: None)[0] == b""
    assert not untouched.opened


def test_actual_windows_synthesis_to_memory_and_actual_vosk():
    if sys.platform != "win32" or not (model_path() / "am" / "final.mdl").is_file():
        pytest.skip("Servono Windows e il modello italiano Vosk locale.")
    vosk = pytest.importorskip("vosk")
    pytest.importorskip("sounddevice")
    executable, args = windows_speech_command()

    def synth(**request):
        payload = json.dumps(request).encode("ascii") + b"\n"
        result = subprocess.run([executable, *args], input=payload, capture_output=True, timeout=16)
        assert result.returncode == 0, result.stdout.decode("utf-8", errors="replace")
        return json.loads(result.stdout)

    voices = synth(mode="voices")["voices"]
    if not voices:
        pytest.skip("Nessuna voce italiana installata in Windows.")
    vosk.SetLogLevel(-1)
    model = vosk.Model(str(model_path().resolve()))
    for phrase, expected, rate in (("Analizza la posizione.", "analyse", 0), ("A chi tocca?", "turn", 0),
                                   ("Spiega la mossa.", "explain", -1), ("Accendi il robot.", None, 0)):
        output = synth(mode="sample", text=phrase, volume=85, rate=rate, voice=voices[0]["id"])
        with wave.open(io.BytesIO(base64.b64decode(output["wav"])), "rb") as audio:
            assert audio.getnchannels() == 1 and audio.getsampwidth() == 2
            text, confidence = decode(vosk, model, audio.readframes(audio.getnframes()), audio.getframerate())
        assert voice_intent(text, confidence) == expected
