# Registro attività

Per lo stato corrente e le nuove segnalazioni, usa il [registro di progetto](../registro/README.md). Qui restano le tappe e i criteri di accettazione per versione.

## Code Quality & Performance Edition · 0.4.7.post2

| Attività | Ambito | Accettazione |
|---|---|---|
| TASK-006 | ALL | Inventario e mappa dei moduli, misure di riferimento e finali negli stessi scenari, ottimizzazioni con risultati robotici identici, regressione completa, documentazione tecnica in `docs/architecture/` e `docs/optimization/` |

## Continuità del progetto · 0.4.7.post1

| Attività | Ambito | Accettazione |
|---|---|---|
| PORT-01 | ALL | Manifesto Windows fissato, checksum delle fonti e ambiente indipendente |
| PORT-02 | ALL | Backup degli elaborati originali, hash verificati, conservazione della migrazione precedente |
| PORT-03 | ALL | Rilettura dei 194 checkpoint, indice degli elaborati e limiti della ripresa |

[Ripristino](../guide/RESTORE_GUIDE.md) · [Indice campagne](../common/CAMPAIGN_INDEX.md) · [Verifiche](../prove/TEST_REPORT.md)

## 0.4.7.post1 · UI & UX Edition

| Attività | Ambito | Accettazione | Evidenza |
|---|---|---|---|
| UX047-01 | CORE | Baseline locale identificata. Avvio, navigazione e dashboard usano stati e pannelli effettivi | `baseline-ui-ux-0.4.7`, [interfaccia](../ui/INTERFACCIA.md) |
| UX047-02 | CORE e VISION | Due clic, trascinamento, tastiera, rotazione e promozione. Prima risposta del Nero su loopback, conferma dallo stream, Fair Play e webcam simulata | [Rapporto prove](../prove/TEST_REPORT.md) |
| UX047-03 | ALL | Selettore dei quattro profili, pannelli tecnici, preferenze preesistenti e layout adattivo | [Rapporto prove](../prove/TEST_REPORT.md) |
| UX047-04 | CORE | Temi, Concentrazione, screenshot e documentazione riproducibili | [Interfaccia](../ui/INTERFACCIA.md) · [Sistema grafico](../ui/DESIGN_SYSTEM.md) |

## 0.4.7 · Physical Online Chess

| Attività | Ambito | Accettazione | Evidenza |
|---|---|---|---|
| V47-01 | CORE e VISION | Per Bianco e Nero, confermare una mossa fisica univoca, attendere Lichess e verificare la replica prima di abilitare la successiva | [Prove simulate](../prove/TEST_REPORT.md) |
| V47-02 | CORE e VISION | Verificare errori, mosse speciali, inventario originale, riconnessione, passaggio al digitale e Fair Play | [Prove simulate](../prove/TEST_REPORT.md) |
| V47-03 | VISION | Provare una partita amichevole con l’account, il set e la webcam dell’utilizzatore | [Collaudo personale da eseguire](../common/ONLINE_MULTIPLAYER.md) |

## 0.4.6 · Online Multiplayer

| Attività | Ambito | Accettazione | Evidenza |
|---|---|---|---|
| V46-01 | CORE | Verificare token e identità, abbinare, accettare mosse solo dallo stream e ripristinare orologi e posizione | [Mock HTTP e Qt](../prove/TEST_REPORT.md) |
| V46-02 | CORE | Bloccare UCI, allenamento, revisione, voce strategica e web fino alla conclusione verificata | [Fair Play](../common/ONLINE_FAIR_PLAY.md) |
| V46-03 | CORE | Sfide esplicite, recupero, profilo Chess.com, storico concluso e PGN nello stesso flusso di revisione | [Mock e API pubbliche](../prove/TEST_REPORT.md) |
| V46-04 | CORE | Collegamento dell’account personale e partita amichevole | Partita completa confermata dall’utilizzatore con l’Anteprima 2 |
| V46-05 | VISION e robotica | Conferma webcam senza suggerimenti e futura replica robotica di una mossa avversaria confermata | Webcam trattata in V47. Collaudo robotico separato |
| V46-06 | CORE | Dopo 1.d4, verificare dal lato del Nero selezione, invio, conferma e conto alla rovescia. Gestire la perdita del solo flusso notifiche e bloccare l’invio se cade il flusso della partita | [Regressione del primo turno](../prove/TEST_REPORT.md) |
| V46-07 | CORE | Riprodurre 1.c4 con flussi HTTP reali su loopback, finestra massimizzata e invio da clic, trascinamento e tastiera. Mantenere un resoconto tecnico anche alla conclusione | Verificato con dati sintetici. Una partita reale è stata completata dall’utilizzatore |
| V46-08 | CORE | Rendere riconoscibili turno, orologi e risultato. Tenere disponibili mosse e comandi, rientrare nell’abbinamento senza avviare una ricerca | [Verifiche Qt dell’Anteprima 3](../prove/TEST_REPORT.md) |

| Attività | Ambito | Stato | File e verifica |
|---|---|---|---|
| Smart Chess Assistant | CORE e aggancio alla posizione fisica confermata | Anteprima 0.4.4 sul ramo `codex/hybrid` | [Guida](../common/SMART_CHESS_ASSISTANT.md) · [Test](../prove/TEST_REPORT.md) |
| Assistente vocale italiano | CORE, Windows Speech e Vosk | Anteprima 0.4.5 sul ramo `codex/hybrid` | [Guida](../common/ITALIAN_VOICE_ASSISTANT.md) · [Test](../prove/TEST_REPORT.md) |

## Configurazioni robotiche indipendenti

| Attività | Configurazione e priorità | Stato e limite | File e verifica | Commit |
|---|---|---|---|---|
| CORE-001 | CORE · Alta | Profili e identificatori indipendenti, dati storici migrabili come Desktop | `geometry.py`, `motion.py`, `session.py`; test di rifiuto incrociato | `8c7091a` |
| CORE-002 | CORE · Alta | Selettore Qt e HTTP locale con la stessa sessione, cambio bloccato durante il moto | `gui.py`, `hardware_panel.py`, `robotics/web.py`; test di integrazione | `f657fd1` |
| VISION-001 | VISION · Alta | Regressione dei modelli e della visione assistita. Per Overhead verifica ottica sintetica | Suite `vision` e misure di occlusione | `f657fd1` |
| DESKTOP-001 | DESKTOP · Alta | Baseline, configurazioni, campagna e prova e8c8 preservate. Verifica hardware aperta | Tag e [rapporto Desktop](../desktop/DESKTOP_TEST_REPORT.md) | `5063e35` |
| OVERHEAD-001 | OVERHEAD · Alta | Riferimento invertito, piano e 32 originali verificati in simulazione | `robotics/overhead.py`, `test_overhead.py`; confronto diretto e inverso | `8c7091a` |
| OVERHEAD-002 | OVERHEAD · Alta | Analisi quote, collisioni e vassoi. Copertura integrale e validazione fisica aperte | [Compatibilità Overhead](../overhead/OVERHEAD_HARDWARE_COMPATIBILITY.md) | `8c7091a` |
| OVERHEAD-003 | OVERHEAD · Alta | Struttura virtuale valutata geometricamente, specifiche di sostegno da ottenere | [Struttura Overhead](../overhead/OVERHEAD_STRUCTURE_DESIGN.md) | `8c7091a` |
| HYBRID-001 | Overhead Hybrid · Fase 1 | Progetto meccanico preliminare P01 consegnato, verifiche fisiche aperte | [CAD e distinta](../../hardware/overhead/hybrid/README.md) | `3931142` |
| HYBRID-002 | Overhead Hybrid · Fase 2 | Terzo profilo in Qt, web e simulatore 3D. Sette trasferimenti nominali verificati, uno con timeout (BUG-001 nel [registro](../registro/README.md)) | [Integrazione e test](../../hardware/overhead/hybrid/INTEGRAZIONE.md) | Ramo `codex/hybrid` |
| HYBRID-003 | CORE · Fase 3 | Teach & Playback virtuale per Desktop, Printed e Hybrid in Qt e web locale | [Guida](../common/TEACH_PLAYBACK.md) · [Test](../prove/TEST_REPORT.md) | Ramo `codex/hybrid` |
| HYBRID-004A | CORE · Fase 4A | Diagnostica emulata in Qt e web, acquisizione virtuale in Teach & Playback, USB di sola lettura predisposta | [Guida](../common/ROBOT_DIAGNOSTICS.md) · [Test](../prove/TEST_REPORT.md) | Ramo `codex/hybrid` |
| HYBRID-004B | CORE · Fase 4B | Calibrazione virtuale guidata, stima dei 64 candidati, verifica individuale e salvataggio per geometria e configurazione | [Guida](../common/GUIDED_CALIBRATION.md) · [Test](../prove/TEST_REPORT.md) | Ramo `codex/hybrid` |
| DESKTOP-004C | CORE e Desktop · Fase 4C | Profilo Laterale 50 cm e selettore 3D sincronizzato. 38/64 caselle con tutte le prese statiche e 30/30 depositi statici. 0/12 trasferimenti nel campione | [Fattibilità e pianta](../../hardware/desktop/lateral_500/FATTIBILITA.md) | Ramo `codex/hybrid` |
| DESKTOP-004D | Desktop Laterale · Fase 4D | Diagnosi di quattro casi e correzione della scelta della presa. h2 → h3 supera il preflight. Il profilo resta sperimentale | [Diagnosi ed evidenze](../../hardware/desktop/lateral_500/DIAGNOSI_4D.md) | Ramo `codex/hybrid` |
| DESKTOP-004E | Desktop Laterale e CORE · TASK-002 | Campagna di copertura A–E. Presa del re a 60 mm, ricerca a strati e rifiuto immediato delle prese fuori portata. Tutte le mosse raggiungibili riescono (B 856/856, C 103/103, D 1483/1483), 32/64 caselle e 30/30 depositi. Il 100 % non è raggiungibile con un montaggio laterale. Varianti e rimedi del livello E in attesa di decisione | [Copertura](../../hardware/desktop/lateral_500/COPERTURA.md) · [Collaudo da eseguire](../../hardware/desktop/lateral_500/COLLAUDO.md) | Ramo `codex/desktop-lateral-copertura` |


## 0.4.3 · Stabilità robotica

| Attività | Accettazione |
|---|---|
| Baseline | Tag Anteprima 3 e regressione Windows separata |
| V42-01 | Identica discesa rifiutata prima della correzione. Sequenza verificata con il nuovo preflight nella scena ricostruita |
| Arrocchi | Quattro casi, due ordini di trasferimento e inventario finale identico |
| Banco | Stesso protocollo per le misure confrontate. Valori simulati separati dalle quote misurate |
| Campagna | 20 scenari con Stockfish, esiti e interruzioni riproducibili |
| Fase fisica | M11–M13 aperte fino a banco misurato e collaudo supervisionato |

**Visione semplificata** — Baseline `baseline-vision-default`, flusso webcam/gioco, preferenze, calibrazione e diagnostica. Profilo Default conservato. Collaudo con una nuova sessione della webcam dell’utilizzatore e provider GPU alternativi da verificare separatamente. V42-01 conserva il caso e8c8.

## Visione neurale 0.4.2

| ID | Evidenza attesa | Stato |
|---|---|---|
| Visione 42-1 | Copia della versione effettivamente installata, hash dei sorgenti e ripetizione della regressione | Baseline conservata. La regressione dell'anteprima supera 242 test su Windows Python 3.12 e 242 su Windows Python 3.13. |
| Visione 42-2 | Inferenza ONNX locale, riconoscimento libero e confronto con sistema classico | Anteprima Windows e confronto preliminare verificati. |
| Visione 42-3 | Conferma ibrida su più fotogrammi, campo coperto e mosse speciali | Verificata su 38 sequenze sintetiche e sul caso locale e2e4. Il nuovo percorso MobileNet ha confermato 8/8 mosse nel primo video pubblico e il primo scambio nella partita fisica contro Stockfish. |
| Visione 42-4 | Pesi generalizzabili, video indipendenti, benchmark prestazioni e distribuzione | Due video con 8/8 e 6/6 conferme, confronti fotografici e misure CPU. Pacchetto portatile per l'anteprima personale verificato da installazione pulita, con cinque modelli scaricati dalle fonti. Restano da ampliare i set indipendenti e definire i pesi per eventuali altre forme di distribuzione. |

V42-01, il caso cinematico dell'arrocco lungo nero e8c8, è stato assegnato alla versione dedicata all'affidabilità robotica.

| ID | Priorità | Dipendenze | Attività e criterio di accettazione | Stato |
|---|---|---|---|---|
| M0-01 | Alta | — | Inventario, fonti, requisiti, architettura e registri presenti | Completata |
| M1-01 | Alta | M0 | Regole, esiti e archivio con replay legale e rifiuto dei dati corrotti | Completata |
| M2-01 | Alta | M1 | UCI con limite di calcolo, errore esplicito e risposta Stockfish verificata | Completata |
| M3-01 | Alta | M1, M4, M10 | Desktop italiano con partita, controllo, calibrazione e persistenza verificati | Completata |
| M4-01 | Alta | M0 | Simulatore con scena, pinza, arresto e recupero verificabili | Completata |
| M4-02 | Alta | M4-01, M5-01 | Catena articolata dal modello Waveshare, cinematica diretta e inversa con verifica numerica e vista 3D | Completata |
| M5-01 | Alta | M0 | Mappa calibrabile con trasformazione casella/coordinata e rifiuto dati non validi | Completata |
| M6-01 | Alta | M4, M5 | Preflight e traiettorie con sicurezza e mosse speciali testate | Completata |
| M6-02 | Alta | M4-02, M6-01 | Verifica articolare e collisioni del modello durante la sequenza simulata e partita completa | Completata |
| M7-01 | Alta | M0 | Codifica Waveshare e trasporti provati con doppî locali, timeout e guasti | Completata |
| M8-01 | Alta | M0 | Rettifica e osservazione su immagini e video di prova | Completata |
| M9-01 | Alta | M1, M8 | Mossa dedotta soltanto da osservazione compatibile e univoca | Completata |
| M10-01 | Alta | M1, M2, M6, M9 | Turno completo con verifiche visive, gestione guasti e partita riproducibile | Completata |
| M11-01 | Alta | M5, M7, banco e permesso | Calibrazioni misurate e firmate | Bloccata · hardware da acquistare e collaudo autorizzato |
| M12-01 | Alta | M11 | Precisione, arresto e collisioni collaudati con supervisione | Bloccata · hardware da acquistare e collaudo autorizzato |
| M13-01 | Alta | M12 | Partita fisica verificata e registrata | Bloccata · hardware da acquistare e collaudo autorizzato |
| M14-01 | Media | M10 | Distribuzione locale installabile, regressione e manuale | Completata |

## Versione 0.2.0

| ID | Dipendenze | Criterio di accettazione | Stato |
|---|---|---|---|
| V2-01 | v0.1.0 | Baseline Git, test, audit e modelli verificati | Completata |
| V2-02 | V2-01 | Parametri meccanici validati, FK/IK riferita alle fonti, presa e collisioni riproducibili | Completata |
| V2-03 | V2-02 | Mappa 64 caselle, dieci misure, A e B, montaggi alternativi e rapporto riproducibile | Completata |
| V2-04 | V2-02 | Viewport interattivo e controllo reale della simulazione | Completata |
| V2-05 | V2-04 | Dashboard, gioco, modalità, archivi, controlli, diagnostica, impostazioni | Completata |
| V2-06 | V2-05 | Visione con griglia, occupazione, affidabilità e diagnostica verificata | Completata |
| V2-07 | V2-03–06 | Suite, misure di prestazione, prova Windows, documentazione, release 0.2.0 | Completata |

## Versione 0.3.0

| ID | Priorità | Dipendenze | Criterio | Stato |
|---|---|---|---|---|
| V3-01 | Alta | v0.2.0 | Riproduzione dei 156 test, partite e tre confronti di riferimento | Completata |
| V3-02 | Alta | V3-01 | Inventario persistente di 32 identità, promozioni e depositi condivisi, modalità digitale | Completata |
| V3-03 | Alta | V3-02 | Ricerca alternativa, collisioni, arresto, regressione e audit dei modelli Waveshare | Completata in simulazione |
| V3-04 | Alta | V3-03 | Ottimizzazione, campagna caselle e depositi, confronto e rapporto di acquisto | Completata. Il traguardo 64/64 resta aperto e quantificato |
| V3-05 | Alta | V3-02–04 | GUI comune 3D, inventario, diagnostica, editor numerico e analisi | Completata |
| V3-06 | Alta | V3-02–05 | Regressione Python 3.12 e 3.13, prove native Windows, archivi e rilascio locale | Completata |

## Versione 0.4.0

| ID | Priorità | Dipendenze | Accettazione | Stato |
|---|---|---|---|---|
| V4-01 | Alta | v0.3.0 | Riprodurre i 176 test e identificare i limiti delle traiettorie | Verificata |
| V4-02 | Alta | V4-01 | Misure ottiche, orientamento, mano, qualità e stabilità verificati con fotogrammi | Verificata |
| V4-03 | Alta | V4-02 | Proiezione della scena 3D e dataset annotato, riproducibili e separati dalle osservazioni | Verificata |
| V4-04 | Alta | V4-02–03 | Stato esplicito, verifica prima e dopo il turno, rilevazione guasti, 32 originali | Verificata |
| V4-05 | Alta | V4-02–04 | Scheda Visione con doppia anteprima, diagnostica, configurazione e acquisizione asincrona | Verificata |
| V4-06 | Alta | V4-03–05 | Partite e campagne ottiche, hardware, benchmark, documentazione e pacchetti Windows | Verificata |
| V5-01 | Media | V4-06, M11 | Misurare la pinza per valutare apertura di avvicinamento regolabile e montaggi aggiuntivi | Da verificare al banco |

## Versione 0.4.1

| ID | Priorità | Dipendenze | Accettazione | Stato |
|---|---|---|---|---|
| V41-01 | Alta | v0.4.0 | Regressione di partenza, piano e ripresa Git | Verificata, 196 test |
| V41-02 | Alta | V41-01 | Acquisizione distinta dall'analisi, selezione backend, ultimo fotogramma e guasti con sorgenti doppie | Verificata con sorgenti di test |
| V41-03 | Alta | V41-02 | Calibrazione dal vivo, profili e stabilità verificati su immagini e video | Verificata con fotogrammi e video locali |
| V41-04 | Alta | V41-01, V41-03 | Partita con conferme ottiche e Stockfish, 32 originali e recupero senza pianificazione robotica | Verificata su tre partite e casi speciali |
| V41-05 | Alta | V41-03–04 | Vista osservata, ritardi misurati, prove con Stockfish, guide e pacchetto Windows | Verificata, 215 test per interprete e prova nativa |
| V41-06 | Alta | V41-05, banco webcam | Collaudo fisico avviato dall'utilizzatore | In attesa di collaudo |
| V42-01 | Alta | v0.4.0 | Riprodurre la traiettoria e8c8. Discesa su d8: nessun assetto articolare continuo e libero per (126.0, 270.0, 22.0). Ricerca terminata dopo 16 alternative. Verificare la correzione con la scena ricostruita, mantenendo i controlli | Simulazione verificata |
