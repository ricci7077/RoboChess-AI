# Importazione delle partite

Pagina **Archivio › Importa partite**. Codice: [`archive_import.py`](../../robochess/archive_import.py)
(conversione), [`archive_sync.py`](../../robochess/archive_sync.py) (lavori annullabili),
[`online_providers.py`](../../robochess/online_providers.py) (richieste HTTP).

Principi comuni:

- I file originali non vengono mai modificati, spostati o cancellati.
- L'importazione lavora nel thread dell'archivio a lotti di 100 partite: l'interfaccia resta reattiva e
  l'operazione si può annullare; i lotti già salvati restano nell'archivio.
- Alla fine compare il riepilogo: importate, aggiornate, già presenti, non valide, ignorate e i primi problemi.
  Lo storico delle importazioni è nella stessa pagina (tabella `imports`).
- Durante una partita online contro persone la pagina è bloccata dal Fair Play.

## File PGN e salvataggi RoboChess

- **Scegli file…** (PGN o JSON) oppure **Cerca in una cartella…**: la ricerca è ricorsiva, salta `.git`, `.venv`,
  cartelle nascoste e collegamenti simbolici, e propone solo `.pgn` e i JSON riconosciuti come salvataggi
  RoboChess. Ogni file trovato ha una casella da deselezionare.
- Limiti: PGN fino a 50 MiB, JSON fino a 4 MiB, 1 200 semimosse per partita.
- PGN con più partite, posizioni iniziali FEN (`SetUp`/`FEN`), commenti, NAG e varianti: il PGN originale è
  conservato con commenti e varianti; le intestazioni non mappate finiscono in `extra`.
- Non importate (contate come «non valide»): varianti diverse dagli scacchi standard, errori di lettura, mosse
  illegali, partite senza mosse. Un file malformato non interrompe gli altri.
- **I tuoi nomi**: se uno solo dei due giocatori ha uno dei nomi indicati, la partita riceve il colore e il profilo
  scelti. Se nessuno o entrambi corrispondono, la partita resta senza colore (nessuna attribuzione ambigua).
- Salvataggi JSON di RoboChess (`partita*.json`): colore dal file, Stockfish come avversario, modalità dedotta
  (digitale, simulazione o fisica); data sconosciuta (la data del file è annotata in `extra`, non usata come data
  della partita); partite non concluse importate come «interrotte».
- Link `lichess.org` o `chess.com` nelle intestazioni `Link`/`Site`: la partita riceve l'identificativo ufficiale e
  non verrà duplicata da un'importazione online successiva.

## Lichess

- Endpoint ufficiale di esportazione `GET /api/games/user/{username}` in NDJSON, **senza token**: solo partite
  pubbliche. Nessun token viene chiesto o salvato.
- Modalità: **Solo partite nuove** (incrementale, riprende dal cursore), **Storico completo**, **Periodo**
  (`since`/`until`), **Ultime partite** (`max`).
- Parametri: `moves`, `pgnInJson`, `tags`, `opening`, `evals`, `finished=true`, `ongoing=false`, `perfType` delle
  sole cadenze standard; ordinamento `dateAsc` (storico e aggiornamento) o `dateDesc` (ultime partite).
- Una richiesta alla volta (stessa coda per host del gioco online), `User-Agent` identificativo, stream con timeout
  di inattività di 25 s. Con HTTP 429 l'importazione si ferma e le richieste successive attendono il tempo imposto.
- Cursore: la data di creazione più recente dei **lotti salvati**; avanza solo con ordinamento crescente, quindi
  dopo un errore o un annullamento l'aggiornamento riprende senza perdite né duplicati.
- Partite `created`/`started` ignorate; `aborted` e `noStart` archiviate come «annullate» (escluse dalle
  statistiche). Avversario IA Lichess registrato come motore («Stockfish Lichess livello N»).
- Valutazioni del server (se la partita è stata analizzata su Lichess) salvate come analisi con motore
  «Lichess (analisi del server)».
- Apertura: quella fornita da Lichess (fonte «piattaforma»).

## Chess.com

- PubAPI pubblica in sola lettura: `/pub/player/{username}/games/archives` e poi un archivio mensile alla volta,
  in serie (nessuna richiesta parallela). Nessuna API privata, nessuno scraping, nessun accesso all'account.
- Modalità: **Solo mesi nuovi** (riprende dall'ultimo mese salvato, che viene riletto per le partite aggiunte nel
  frattempo), **Tutti gli archivi**, **Intervallo di mesi**.
- Partite con regole diverse dagli scacchi standard ignorate. Codici di risultato tradotti in italiano;
  `time_class`, rating, link, accuratezze fornite da Chess.com (in `extra`, mai ricalcolate) e URL ECO conservati.
- Apertura classificata con il dataset ECO locale (l'URL ECO di Chess.com resta disponibile in `extra`).

## Duplicati

L'archivio cerca una partita esistente in quest'ordine:

1. stessa piattaforma e stesso identificativo ufficiale (indice unico);
2. stesso `uid` (le partite locali sono riconosciute **solo** così: due partite locali con le stesse mosse restano
   distinte);
3. stessa sorgente e stessa posizione nello stesso file (`hash del file#indice`): reimportare un file non duplica.
   Le partite di un file identico già archiviate non vengono nemmeno rilette (contate come «già presenti»);
4. stessa impronta (mosse, posizione iniziale, risultato, giocatori, date, `Event`, `Round`) proveniente da un
   **altro** file; identificativi ufficiali diversi non sono mai uniti.

Due partite con le stesse mosse ma giocatori, date o eventi diversi restano distinte. Quando una partita già
presente viene aggiornata, i metadati mancanti nella nuova fonte non cancellano quelli esistenti; note personali,
profilo assegnato, PGN annotato e analisi restano invariati.

## Partite giocate in RoboChess

- **Locali** (digitale, simulazione, scacchiera fisica): salvate automaticamente «in corso» al più ogni 5 s, subito
  alla conclusione. Se la partita viene sostituita o il programma chiuso, resta «interrotta» e si può riprendere da
  **Le mie partite › Riprendi partita**. Dopo una chiusura imprevista, al riavvio le partite rimaste «in corso»
  diventano «interrotte».
- **Lichess in RoboChess**: archiviate solo quando il server conferma la conclusione; una disconnessione non è una
  sconfitta e non produce una partita archiviata.
