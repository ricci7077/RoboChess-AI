"""Vista informativa del configuratore su loopback."""
from html import escape

import chess

from .fair_play import FAIR_PLAY_MESSAGE, fair_play


def snapshot(panel):
    controller = panel.controller
    game = controller.game
    return {
        "provider": str(controller.api.provider if game or controller.profile else panel.provider.currentText()),
        "connection": (controller.connection if game or controller.profile or panel.provider.currentIndex() == 0
                       else panel.chess_com.status.text()),
        "fair_play": FAIR_PLAY_MESSAGE if fair_play.active else "Fair Play inattivo",
        "game": game.id if game else "",
        "players": tuple(game.players[color].label for color in (chess.WHITE, chess.BLACK)) if game else (),
        "clocks": tuple(game.clock_label(color) for color in (chess.WHITE, chess.BLACK)) if game else (),
        "moves": game.notation if game else (),
        "turn": ("Bianco" if game.board.turn else "Nero") if game and not game.finished else "",
        "result": game.result if game else "",
        "pieces": tuple(piece.unicode_symbol() if (piece := game.board.piece_at(square)) else ""
                        for square in chess.SQUARES) if game else (),
        "active": bool(game and not game.finished),
    }


def page(state, _token, _message):
    detail = "<p>Nessuna partita aperta.</p>"
    if state["game"]:
        cells = []
        for rank in reversed(range(8)):
            for file in range(8):
                square = chess.square(file, rank)
                background = "light" if (file + rank) % 2 else "dark"
                name = chess.square_name(square)
                piece = escape(state["pieces"][square])
                cells.append(f'<span class="{background}" title="{name}" aria-label="{name} {piece}">{piece}</span>')
        board = "".join(cells)
        white, black = map(escape, state["players"])
        wc, bc = map(escape, state["clocks"])
        turn = f"Turno: {escape(state['turn'])}" if state["turn"] else escape(state["result"])
        moves = escape(" ".join(state["moves"])) or "—"
        detail = f"""<p>Partita {escape(state['game'])} · {turn}</p>
<p>Bianco {white} · {wc} &nbsp; Nero {black} · {bc}</p>
<div role="group" aria-label="Scacchiera" class="board">{board}</div>
<p>Mosse confermate: {moves}</p>"""
    refresh = '<meta http-equiv="refresh" content="2">' if state["active"] else ""
    return f"""<!doctype html><html lang="it">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{refresh}
<title>Online · RoboChess AI</title>
<style>body{{font:1rem system-ui;color:#e5ebf6;background:#141a24;margin:0}}
main{{max-width:45rem;margin:2rem auto;padding:1.5rem}}a{{color:#9bc3ff}}
.board{{display:grid;grid-template-columns:repeat(8,1fr);max-width:28rem}}
.board span{{aspect-ratio:1;display:grid;place-items:center;color:#18212c;font-size:clamp(1.05rem,5vw,2.1rem)}}
.light{{background:#ddcbb0}}.dark{{background:#977658}}</style>
<main><h1>Online · {escape(state['provider'])}</h1>
<p role="status">{escape(state['connection'])}</p><p><strong>{escape(state['fair_play'])}</strong></p>
{detail}<p><a href="/online">Aggiorna</a> · <a href="/">Configurazione locale</a></p></main></html>"""
