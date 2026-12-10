"""BUG-016: la sostituzione atomica dei file JSON resiste ai blocchi temporanei di Windows."""
import json
import os

import pytest

from robochess import game
from robochess.game import Game, write_json


def test_transient_permission_error_is_retried(tmp_path, monkeypatch):
    path = tmp_path / "partita.json"
    original, calls = os.replace, []

    def flaky(source, target):
        calls.append(target)
        if len(calls) < 3:
            raise PermissionError(5, "Accesso negato")
        original(source, target)

    monkeypatch.setattr(game.os, "replace", flaky)
    monkeypatch.setattr(game, "sleep", lambda _: None)
    write_json(path, {"a": 1})
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 1}
    assert len(calls) == 3
    assert [p.name for p in tmp_path.iterdir()] == ["partita.json"], "nessun file temporaneo residuo"


def test_persistent_permission_error_is_raised_and_keeps_the_previous_file(tmp_path, monkeypatch):
    path = tmp_path / "partita.json"
    write_json(path, {"versione": "precedente"})
    waits = []
    monkeypatch.setattr(game.os, "replace", lambda *_: (_ for _ in ()).throw(PermissionError(5, "Accesso negato")))
    monkeypatch.setattr(game, "sleep", waits.append)
    with pytest.raises(PermissionError):
        write_json(path, {"versione": "nuova"})
    assert json.loads(path.read_text(encoding="utf-8")) == {"versione": "precedente"}
    assert [p.name for p in tmp_path.iterdir()] == ["partita.json"]
    assert 0 < sum(waits) <= 2, "attesa limitata"


def test_other_errors_are_not_retried(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(game.os, "replace", lambda *_: calls.append(1) or (_ for _ in ()).throw(OSError(28, "Disco pieno")))
    monkeypatch.setattr(game, "sleep", lambda _: None)
    with pytest.raises(OSError):
        write_json(tmp_path / "x.json", {})
    assert calls == [1]


def test_repeated_saves_and_loads_do_not_fail(tmp_path):
    path = tmp_path / "partita.json"
    played = Game()
    for _ in range(300):
        played.save(path)
        assert Game.load(path).board.fen() == played.board.fen()
