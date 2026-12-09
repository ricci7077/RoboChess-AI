# Sistema grafico di RoboChess AI

`robochess/design.py` riunisce i temi, la palette Qt, gli stili QSS, il menu laterale, le icone vettoriali e i pannelli espandibili. L’identità usa Segoe UI 10 pt per l’interfaccia, impostato anche come carattere dell’applicazione perché finestre di dialogo, barra di stato e cambi di tema lo conservino, e Consolas per gli orologi. La finestra principale misura almeno 744 × 440 px. Il marchio originale rappresenta una torre. Lo SVG locale alimenta l’icona della finestra Qt e il file ICO multirisoluzione è disponibile per i collegamenti Windows.

| Ruolo | Ardesia |
|---|---|
| Sfondo | `#0F172A` |
| Superficie | `#172238` |
| Controllo | `#1E293B` |
| Bordo | `#475569` |
| Testo e testo secondario | `#F1F5F9`, `#A9B8CD` |
| Accento e selezione | `#78ACFF`, `#243D62` |
| Esito positivo, avviso e arresto | `#7EE0B0`, `#F8C477`, `#A33547` |

Il colore accompagna sempre l’etichetta o l’indicatore testuale del turno, dello stato della connessione, dell’arresto o della conferma. La selezione delle pagine usa bordo e peso tipografico. Le azioni principali, i campi e la navigazione mantengono indicatori di focus. Le icone seguono un reticolo SVG da 24 unità e sono accompagnate da testo o nome accessibile.

La scacchiera in `robochess/views.py` condivide coordinate, colori, dimensione e indicatore dell’ultima mossa. Il renderer e il rilevamento dei clic usano la stessa geometria quadrata. I cinque temi della scacchiera sono indipendenti dal tema dell’applicazione. Stile dei pezzi e animazioni estetiche sono attività residue.

I pannelli con controlli tecnici usano scorrimento e divisori. Il menu si riduce sotto 1080 pixel logici e durante Concentrazione. Le pagine web locali del configuratore, dell’allenatore e di Online riusano la palette Ardesia tramite proprietà CSS. Per Teach & Playback, calibrazione e diagnostica nel browser restano le impaginazioni esistenti.

Le schermate si rigenerano con `.\.venv\Scripts\python -m scripts.capture_desktop_ui` su Windows. L’opzione `--check-layout` misura gli ingombri senza salvare immagini e usa partite Lichess simulate.
