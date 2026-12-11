import json
import os
import sys
from time import monotonic, sleep

import chess
import chess.engine as uci
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from robochess.coach import Analysis, Candidate
from robochess.coach_qt import FREE, REVIEW, TRAINING
from robochess.gui import MainWindow
from robochess.physical_game import OpticalProposal, PhysicalGame, PhysicalPhase
from robochess.session import Session


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    transport = """
import json, sys, time
job = json.loads(sys.stdin.readline())
if job["mode"] == "voices":
    print(json.dumps({"voices": [{"id": "test-it", "name": "Voce italiana simulata"}]}), flush=True)
elif "provoca errore" in job["text"]:
    print(json.dumps({"error": "Uscita audio simulata non disponibile."}), flush=True)
    sys.exit(1)
else:
    time.sleep(.25)
    print('{"spoken":true}', flush=True)
"""
    monkeypatch.setattr("robochess.voice_qt.windows_speech_command", lambda: (sys.executable, ["-c", transport]))
    app = QApplication.instance() or QApplication([])
    window = MainWindow(Session(digital=True), preferences=tmp_path / "preferenze.json", verify_engine=False)
    window.show()
    app.processEvents()
    yield app, window
    window.close()
    app.processEvents()


def _wait(app, condition):
    deadline = monotonic() + 6
    while not condition() and monotonic() < deadline:
        app.processEvents()
        sleep(.01)
    assert condition()


def test_tabs_share_coach_and_saved_audio_preferences(desktop):
    app, window = desktop
    voice = window.voice_panel
    coach = window.coach
    assert window.tabs.tabText(window.tabs.indexOf(coach)) == "Allenatore"
    assert window.tabs.tabText(window.tabs.indexOf(voice)) == "Voce"
    window.open_coach()
    assert window.tabs.currentWidget() is coach
    window.tabs.setCurrentWidget(voice)
    _wait(app, lambda: not voice.kind)
    assert voice.synth_voice.findData("test-it") == 1
    assert voice.mic_status.text() == "Microfono spento"
    assert not voice.enabled.isChecked() and not voice.talk.isEnabled()
    voice.enabled.setChecked(True)
    voice.commands.setChecked(True)
    voice.moves.setChecked(False)
    voice.volume.setValue(52)
    voice.rate.setValue(-2)
    voice.synth_voice.setCurrentIndex(1)
    voice.microphone.addItem("Microfono di prova", "Mic · Prova")
    voice.microphone.setCurrentIndex(1)
    window.save_preferences(quiet=True)
    saved = json.loads(window.preferences.read_text(encoding="utf-8"))["voice"]
    assert saved["microphone"] == "Mic · Prova" and saved["voice"] == "test-it"
    loaded = MainWindow(Session(digital=True), preferences=window.preferences, verify_engine=False)
    try:
        assert loaded.voice_panel.preferences() == saved
        assert loaded.voice_panel.mic_status.text() == "Microfono spento"
        assert not loaded.voice_panel.kind
    finally:
        loaded.close()
    window.open_coach()
    assert window.coach is coach and window.tabs.currentWidget() is coach


def test_async_speech_queue_cancellation_and_error_recovery(desktop):
    app, window = desktop
    voice = window.voice_panel
    voice.enabled.setChecked(True)
    voice.say("prima", "manual")
    voice.say("prima", "manual")
    voice.say("seconda", "manual")
    assert voice.kind == "speak" and len(voice.queue) == 1
    _wait(app, lambda: voice.last_response.text() == "seconda")
    voice.say("annuncia", "manual")
    voice.say("accodato", "manual")
    voice.stop_button.click()
    _wait(app, lambda: not voice.kind)
    assert not voice.queue and voice.last_response.text() == "seconda"
    voice.say("provoca errore", "manual")
    _wait(app, lambda: not voice.kind)
    assert "Uscita audio simulata non disponibile" in voice.speech_status.text()
    voice.try_voice.click()
    _wait(app, lambda: "Prova della voce italiana" in voice.last_response.text())


def test_push_to_talk_blocks_own_speech_and_dispatches_only_after_release(desktop, monkeypatch):
    app, window = desktop
    voice = window.voice_panel
    window.tabs.setCurrentWidget(voice)
    _wait(app, lambda: not voice.kind)
    voice.enabled.setChecked(True)
    voice.commands.setChecked(True)
    dispatched = []
    monkeypatch.setattr(voice, "dispatch", dispatched.append)
    start = voice._start

    def run(kind, command, seconds, payload=None):
        if kind == "listen":
            script = """
import sys
print('{"listening":true}', flush=True)
sys.stdin.read()
print('{"listening":false}', flush=True)
print('{"text":"a chi tocca","confidence":[0.98, 0.96, 0.97]}', flush=True)
"""
            command = (sys.executable, ["-c", script])
        return start(kind, command, seconds, payload)

    monkeypatch.setattr(voice, "_start", run)
    voice.say("Durante la voce", "manual")
    voice.listen()
    assert "Attendi la fine" in voice.mic_status.text() and voice.kind == "speak"
    _wait(app, lambda: not voice.kind and monotonic() - voice.last_audio >= .45)
    voice.talk.pressed.emit()
    _wait(app, lambda: "In ascolto" in voice.mic_status.text())
    assert not dispatched and not voice.queue
    voice.say("Non acquisire questa voce", "manual")
    assert not voice.queue
    voice.talk.released.emit()
    _wait(app, lambda: dispatched == ["turn"])
    assert voice.last_command.text() == "a chi tocca" and voice.mic_status.text() == "Microfono spento"


def test_position_change_discards_old_spoken_advice_only(desktop):
    app, window = desktop
    voice = window.voice_panel
    voice.enabled.setChecked(True)
    window.coach.active.setChecked(True)
    voice.say("consiglio precedente", "coach_request")
    voice.say("variante precedente", "explanations")
    voice.say("annuncio confermato", "moves")
    window.session.human_move(chess.Move.from_uci("e2e4"))
    window.coach.sync()
    _wait(app, lambda: not voice.kind)
    assert voice.last_response.text() == "annuncio confermato"
    assert not voice.queue


def test_voice_reuses_current_coach_and_preserves_every_help_level(desktop, monkeypatch):
    app, window = desktop
    voice, coach = window.voice_panel, window.coach
    said, analyses = [], []
    voice.enabled.setChecked(True)
    voice.commands.setChecked(True)
    monkeypatch.setattr(voice, "say", lambda text, category: said.append((text, category)))
    move = chess.Move.from_uci("e2e4")

    def run(board, executable, limits, cancellation, *, review):
        analyses.append((len(board.move_stack), review))
        return Analysis(board.turn, (Candidate((move,), uci.Cp(42), 13),))

    monkeypatch.setattr(coach.analyzer, "run", run)
    voice.dispatch("coach_on")
    assert coach.active.isChecked() and not analyses
    coach.level.setCurrentIndex(2)
    voice.dispatch("clue")
    _wait(app, lambda: coach.job is None)
    assert "centro" in said[-1][0] and "e quattro" not in said[-1][0]
    assert coach.level.currentIndex() == 2 and "e4" not in coach.output.toPlainText()
    voice.dispatch("hint")
    _wait(app, lambda: coach.job is None)
    assert "da e due a e quattro" in said[-1][0]
    coach.mode.setCurrentIndex(FREE)
    voice.dispatch("explain")
    _wait(app, lambda: coach.job is None)
    assert "Perché: occupa il centro in e quattro." in said[-1][0]
    coach.mode.setCurrentIndex(TRAINING)
    voice.dispatch("score")
    _wait(app, lambda: coach.job is None)
    assert said[-1][0] == "Leggero vantaggio del Bianco, circa mezzo pedone."
    coach.mode.setCurrentIndex(REVIEW)
    voice.dispatch("hint")
    assert "mossa selezionata" in said[-1][0] and len(analyses) == 4
    voice.dispatch("coach_off")
    assert not coach.active.isChecked() and not window.session.game.board.move_stack
    voice.dispatch("open_robot")
    assert len(analyses) == 4


def test_announces_only_new_confirmed_moves_and_repeat_uses_current_archive(desktop, monkeypatch):
    _, window = desktop
    voice = window.voice_panel
    said = []
    voice.enabled.setChecked(True)
    voice.commands.setChecked(True)
    monkeypatch.setattr(voice, "say", lambda text, category: said.append((text, category)) if text else None)
    window.automatic.setChecked(False)
    # Partita senza robot dalla finestra «Nuova partita» (0.4.9.dev1), con le scelte predefinite.
    from robochess.game_modes import GameConfig
    window.new_game(GameConfig())
    assert said == [("Inizio partita. Muove il Bianco.", "moves")]
    board = window.session.game.board
    window.session.human_move(board.parse_san("e4"))
    window.refresh()
    window.refresh()
    assert len(said) == 2 and "Il Bianco sposta il pedone da e due a e quattro." == said[-1][0]
    window.session.start_robot(board.parse_san("Nf6"))
    window.refresh()
    assert "Stockfish, con il Nero, sposta il cavallo da gi otto a effe sei. Muove il Bianco." == said[-1][0]
    voice.dispatch("repeat")
    assert said[-1] == ("Stockfish, con il Nero, sposta il cavallo da gi otto a effe sei.", "manual")

    window.replace(Session(digital=True))
    physical = PhysicalGame(window.session.game, chess.WHITE, window.session.sim.profile, mirror=True)
    window.physical = physical
    physical.phase = PhysicalPhase.HUMAN
    move = physical.board.parse_san("d4")
    physical.proposal = OpticalProposal((move,), .9)
    previous = len(said)
    window.update_physical_views()
    assert len(said) == previous
    physical.confirm(move)
    window.update_physical_views()
    assert len(said) == previous + 1 and "di due a di quattro" in said[-1][0]
    physical.status = "Nessuna mossa legale compatibile."
    window.update_physical_views()
    window.update_physical_views()
    assert len(said) == previous + 2 and said[-1][1] == "warnings"


def test_neural_voice_is_preferred_and_falls_back_to_windows(desktop, monkeypatch, tmp_path):
    app, window = desktop
    voice = window.voice_panel
    log = tmp_path / "piper.jsonl"
    neural = """
import json, sys
job = json.loads(sys.stdin.readline())
with open(sys.argv[1], "a", encoding="utf-8") as log:
    log.write(json.dumps(job) + "\\n")
if "guasto" in job["text"]:
    print(json.dumps({"error": "Voce Piper non disponibile: modello assente."}), flush=True)
    sys.exit(1)
print('{"spoken":true}', flush=True)
"""
    monkeypatch.setattr("robochess.voice_qt.piper_command", lambda: (sys.executable, ["-c", neural, str(log)]))
    monkeypatch.setattr("robochess.voice_qt.piper_voices",
                        lambda: [("piper:it_IT-paola-medium", "Paola · voce neurale Piper, qualità media")])
    voice.list_voices()
    _wait(app, lambda: not voice.kind)
    assert voice.synth_voice.itemData(1) == "piper:it_IT-paola-medium"
    assert voice.synth_voice.itemText(2) == "Voce italiana simulata · Windows"
    voice.enabled.setChecked(True)
    voice.rate.setValue(2)
    assert voice.speech_engine() == ("piper", "piper:it_IT-paola-medium")
    voice.say("voce neurale", "manual")
    _wait(app, lambda: voice.last_response.text() == "voce neurale")
    request = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert request == {"mode": "play", "text": "voce neurale", "voice": "piper:it_IT-paola-medium",
                       "volume": voice.volume.value(), "rate": 2}
    # Scelta automatica: un guasto della voce neurale ripete la frase con Windows.
    voice.say("guasto neurale", "manual")
    _wait(app, lambda: voice.last_response.text() == "guasto neurale")
    assert voice.neural_failed and voice.speech_engine() == ("windows", "")
    _wait(app, lambda: not voice.kind)
    assert voice.speech_status.text() == "Voce pronta · Piper non disponibile, uso Windows"
    assert len(log.read_text(encoding="utf-8").splitlines()) == 2
    # Con la voce neurale scelta esplicitamente l'errore resta visibile, senza cambi silenziosi.
    voice.list_voices()
    _wait(app, lambda: not voice.kind)
    voice.synth_voice.setCurrentIndex(1)
    voice.say("guasto esplicito", "manual")
    _wait(app, lambda: not voice.kind)
    assert "modello assente" in voice.speech_status.text() and voice.last_response.text() == "guasto neurale"
    voice.synth_voice.setCurrentIndex(2)
    assert voice.speech_engine() == ("windows", "test-it")
