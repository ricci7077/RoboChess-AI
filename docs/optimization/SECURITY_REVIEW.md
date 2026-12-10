# Revisione di sicurezza

Audit TASK-006 del 10 dicembre 2026 su `0.4.7.post1` (`790f0c4`). Revisione del codice; nessuna prova di
penetrazione, nessun servizio esterno contattato, nessun account usato.

## Esito sintetico

Nessuna vulnerabilità sfruttabile individuata nei percorsi esaminati. Nessuna correzione di sicurezza
applicata; un'osservazione minore e un'analisi non eseguita restano documentate qui sotto.

## Vista web locale (`robochess/robotics/web.py`)

| Controllo | Stato |
|---|---|
| Ascolto | `ThreadingHTTPServer(("127.0.0.1", 0))`: solo loopback, porta casuale, avvio su richiesta dall'interfaccia, chiusura con l'app. |
| DNS rebinding | Ogni pagina confronta l'intestazione `Host` con l'indirizzo effettivo e risponde 404 se diverso. |
| CSRF | Le richieste `POST` richiedono `Host` e `Origin` di loopback e un token `secrets.token_urlsafe(32)` confrontato con `compare_digest`. |
| Ingressi | Dimensione del corpo limitata (4 KiB, profili insegnati 3 × `MAX_PROFILE_BYTES`), `parse_qs` rigoroso con numero di campi limitato, timeout di lettura 2 s. Pagine Allenatore e Online in sola lettura (405). |
| Uscite | Testo con `html.escape`; intestazioni `Content-Security-Policy` (`default-src 'none'`, `frame-ancestors 'none'`) e `X-Content-Type-Options: nosniff`. |
| File serviti | `/ibrido/<chiave>` serve solo documenti di un elenco chiuso (`hybrid_controls.DOCUMENTS`): nessun percorso scelto dal client. |
| Concorrenza | Il thread HTTP non modifica lo stato: invia un segnale al thread Qt e attende un `Future` per al massimo 12 s (503 se occupato). |

Osservazione minore: le esportazioni JSON di Teach e Calibrazione usano il token nella query string
(`/teach/export?token=…`), che può restare nella cronologia del browser locale. Il token vale solo per la
sessione corrente e solo su loopback; non si interviene.

## Gioco online e credenziali

- Origini fisse in HTTPS (`https://lichess.org`, `https://api.chess.com`); il token è inviato solo come
  intestazione `Authorization` alle richieste del provider.
- Token conservato nel Gestore credenziali di Windows (`CredWriteW`/`CredReadW`), campo di inserimento con
  `EchoMode.Password`, svuotato dopo l'accesso. Il file di recupero `online-recovery.json` contiene solo
  account e partite da riconciliare, scritto con `write_json`.
- Nessuna partita online e nessun account usati nei test: il provider mock copre la suite offline.

## Fair Play

`robochess/fair_play.py` è l'unico punto di blocco: `require_local()` e `calculation()` sono usati da motore,
allenatore, spiegazioni, voce, pannello online e finestra principale. Con una partita online attiva ogni
calcolo registrato viene annullato e i nuovi sollevano `FairPlayError`. L'audit non ha modificato questi
percorsi; le ottimizzazioni riguardano pianificazione robotica, disegno 3D e salvataggi.

## Processi, file e archivi

- Processi esterni: Stockfish tramite `python-chess` (eseguibile scelto dall'utente o scaricato con verifica
  SHA-256), voce Piper e Vosk in `QProcess` con argomenti a elenco. Nessun `shell=True`, `eval`, `exec` o
  `pickle` nel pacchetto.
- Archivi: il ripristino estrae solo le voci dichiarate nel manifesto, con `safe_relative` e rifiuto dei
  collegamenti (reparse point) lungo il percorso (`scripts/portability_archive.checked_path`).
- Salvataggi JSON atomici (`write_json`), con il nuovo tentativo limitato di BUG-016.
- File tracciati da Git: nessun file di credenziali, chiavi o `.env` (controllo con `git ls-files`).

## Non eseguito

- Analisi delle vulnerabilità note delle dipendenze (`pip-audit` non installato; nessuna installazione
  aggiunta per regola di progetto). `pip check` non segnala conflitti.
- Prove dinamiche della vista web con un browser e prove con webcam, microfono, seriale o robot reale.
