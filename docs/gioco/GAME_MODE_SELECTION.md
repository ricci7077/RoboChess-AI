# Scelta della modalità di gioco · RoboChess AI 0.4.9.dev1

Edizione «Game Modes & Elo Difficulty», revisione intermedia della 0.4.9: non avvia la 0.4.10 e conserva per
intero l'analisi completa 0.4.9. Difficoltà e limiti dell'Elo sono descritti in
[ENGINE_DIFFICULTY.md](ENGINE_DIFFICULTY.md) e [ELO_LIMITATIONS.md](ELO_LIMITATIONS.md).

## Finestra «Nuova partita»

Il pulsante **Nuova partita** (intestazione della partita locale) apre una sola finestra, con un riepilogo in
basso e i pulsanti **Inizia partita** e **Annulla**. «Annulla» lascia intatta la partita in corso.

| Sezione | Scelte |
|---|---|
| Modalità di gioco | **SENZA ROBOT** (Scacchiera digitale oppure Scacchiera fisica assistita) · **CON ROBOT** (simulazione 3D in una delle quattro configurazioni: Desktop originale, Desktop Laterale 50 cm, Overhead Full 3D Printed, Overhead Hybrid) |
| Avversario | Livello di Stockfish con nome ed Elo, oppure «Stockfish al massimo», oppure «Personalizzato» con cursore e campo numerico |
| Colore | Bianco · Nero · Casuale |
| Tempo di gioco | Senza limite, 3, 5, 10, 15, 15+10, 30, 60 minuti, Personalizzato (minuti 1–180 e incremento 0–60 s) |
| Allenatore | Attivazione facoltativa dell'Allenatore AI durante la partita locale |

Con il Nero o con il colore casuale che assegna il Nero, Stockfish muove per primo appena la partita inizia.
Il tempo di calcolo di Stockfish per mossa resta nelle Impostazioni (pagina «Partita»).

## Le tre modalità

| Modalità | Cosa usa | Cosa non usa |
|---|---|---|
| Senza robot · Scacchiera digitale | Regole degli scacchi (python-chess), Stockfish, orologio, archivio, analisi, Allenatore | Braccio, cinematica inversa, pianificatore, controllo collisioni, simulatore 3D, CAD, calibrazione, webcam, porte seriali, inventario fisico |
| Senza robot · Scacchiera fisica assistita | La pagina Visione AI per riconoscere la scacchiera reale | La webcam non si accende da sola: l'utilizzatore la avvia dalla pagina Visione |
| Con robot (simulazione) | Simulatore 3D, pianificatore e inventario dei 32 pezzi nella configurazione scelta | Nessun comando al robot reale, che resta disabilitato |

Nella modalità digitale tutte le promozioni legali sono disponibili, anche quando il banco fisico non avrebbe il
pezzo nell'inventario. La sessione digitale costruisce la robotica in modo pigro (`Session.robotics_ready`
resta falso): i comandi del braccio nelle pagine di robotica mostrano valori neutri finché non si sceglie una
partita con robot. Le prove `tests/test_game_modes.py` sostituiscono Simulator, cinematica inversa,
`resolve_move`, `plan_route` e `obstacle_check` con funzioni che falliscono, poi giocano una partita digitale
completa con risposta del motore, promozione, salvataggio e archivio.

## Indicazioni durante la partita

- Intestazione: «Senza robot · Digitale» oppure «Con robot · Simulazione · 32 pezzi».
- Pannello del turno: motore e livello («Stockfish 19 · Intermedio — 1600 Elo»), con suggerimento che riporta
  tipo di forza, modalità, configurazione, colore e tempo. Il turno e gli orologi restano nei riquadri dei
  giocatori; con l'incremento Fischer l'orologio aggiunge i secondi a chi ha appena mosso.
- Pulsante **Livello…**: cambia la difficoltà durante la partita (vedi [ENGINE_DIFFICULTY.md](ENGINE_DIFFICULTY.md)).
- Con robot, **Continua senza robot** passa alla modalità digitale.

## Passaggi fra modalità

- **Con robot → senza robot** (pulsante «Continua senza robot», con conferma): si ferma in modo controllato il
  lavoro virtuale (mossa simulata, ricerca in corso), si conservano posizione confermata, cronologia e orologi;
  una mossa simulata non completata non passa mai alla partita digitale. Il cambio è registrato in
  `mode_changes` (semimossa, da, a) e nell'archivio.
- **Senza robot → con robot**: la scena 3D non può verificare che i pezzi fisici o virtuali corrispondano alla
  posizione; il passaggio avviene quindi con una **nuova partita** in modalità con robot.
- La finestra «Nuova partita» può sempre cambiare modalità senza riavviare l'applicazione.

## Preferenze

- Nuova installazione: modalità **senza robot, scacchiera digitale**, livello Intermedio (1600 Elo), Bianco,
  senza limite di tempo.
- L'ultima scelta è salvata in `new_game` nel file delle preferenze, unendo il contenuto esistente: le chiavi
  sconosciute restano, nessuna sovrascrittura indiscriminata.
- Preferenze precedenti: `digital`, `mode`, `minutes` e `skill` vengono letti; un'abilità 0–19 resta
  «Abilità N/20 (impostazione precedente)» senza inventare un Elo, l'abilità 20 diventa «Stockfish al massimo».
  Valori non validi si scartano con una nota e si usa il valore predefinito di quel solo campo.
- La pagina Impostazioni › Partita riporta le stesse scelte nella sezione «Prossima partita».

## Fair Play

Durante una partita online classificata la finestra «Nuova partita» e il cambio di livello sono bloccati da
`robochess/fair_play.py` (eccezione `FairPlayError`), come Allenatore e analisi. Nessuna scorciatoia.

## Verifica grafica

`python -m scripts.capture_game_modes --check-layout` (Qt nativo, dati sintetici in `.local/game-modes-demo/`):
finestra «Nuova partita» senza robot, con robot, personalizzata; partita digitale; partita con robot;
statistiche per livello. 1280×720, 1366×768, 1920×1080 × DPI 100/125/150 % (`QT_SCALE_FACTOR`) × quattro temi:
216 combinazioni, 0 rilievi. Schermate in [docs/ui/screenshots/modalita](../ui/screenshots/modalita/).
