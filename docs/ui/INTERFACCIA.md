# RoboChess AI 0.4.7.post1 · UI & UX Edition

Avvia **Avvia RoboChess.cmd** oppure esegui `.\.venv\Scripts\python -m robochess` dalla radice del progetto. Le nuove installazioni si aprono sulla **Dashboard**. In **Impostazioni → Generale** puoi scegliere la pagina di avvio. Le installazioni precedenti mantengono la scelta salvata.

| Gruppo | Funzioni |
|---|---|
| Home | Dashboard con accessi rapidi, stato effettivo della postazione e partite recenti della sessione quando disponibili |
| Gioca | Partita locale contro Stockfish, Lichess e consultazione pubblica di Chess.com |
| Archivio | Le mie partite, Statistiche, Profili giocatori, Importa partite (dalla 0.4.8) |
| Impara | Allenatore AI e revisione delle partite nello stesso pannello |
| Robotica | Simulatore 3D, Visione AI, Teach & Playback, calibrazione, inventario, hardware e diagnostica |
| Sistema | Assistente vocale, impostazioni, manuale e informazioni |

Il pulsante con tre linee comprime o espande il menu. Quando la finestra si restringe, il menu passa alle sole icone. I comandi conservano un nome accessibile e una descrizione. **Arresta robot** ed **Esc** invocano l’arresto software del banco. **Arresta partita** nella vista fisica e **Abbandona** nella vista Lichess agiscono sulla partita.

## Partita locale e online

**Nuova partita** apre la scelta di modalità (senza robot o con robot), livello di Stockfish con Elo, colore, tempo e Allenatore; l'intestazione mostra sempre la modalità attiva e il pannello del turno il livello, modificabile con **Livello…**. [Modalità di gioco](../gioco/GAME_MODE_SELECTION.md)

- In **Partita locale**, usa due clic, trascina un pezzo oppure digita SAN/UCI. **Nuova partita**, **Apri…**, **Salva…** e **Ruota** sono sopra la scacchiera. Il menu **Azioni partita** contiene PGN, patta e accesso all’allenatore. Per giocare sul solo schermo, scegli **SENZA ROBOT** nella finestra **Nuova partita** (predefinito nelle nuove installazioni).
- In **Gioca online**, seleziona Lichess, collega l’account nella scheda **Collegamento** e passa ad **Abbinamento** per tempo, colore, tipo o sfida. La scheda **Storico partite** carica le partite concluse. **Chess.com** offre profili e storico pubblici. Il gioco diretto è in attesa dell’autorizzazione Connected Board.
- Durante la partita Lichess, le due schede giocatore seguono l’orientamento della scacchiera. Il riquadro a destra mostra turno, ultima mossa confermata, eventuale tempo della prima mossa, mosse e comandi di partita. La riconnessione allo stream è automatica. Se serve collegare nuovamente l’account, il pulsante sopra la scacchiera riapre il collegamento.
- Premi **F11** o il pulsante con i quattro angoli per entrare e uscire da **Concentrazione**. La modalità comprime il menu e riduce i pannelli accessori. Giocatori, cronometri, turno, azioni e Fair Play restano visibili. Nella partita online digitale l’inserimento da tastiera resta disponibile mentre l’elenco mosse è nascosto.
- **Tab** passa dal menu laterale ai controlli della pagina aperta, compreso il campo della mossa UCI. Gli errori degli strumenti ottici usati da Calibrazione e Diagnostica compaiono nella barra di stato.

## Anteprima 3D del banco

Nelle partite locali simulate, il banco 3D compare nella colonna destra, sopra l’elenco delle mosse. È lo stesso simulatore del **Simulatore 3D**: la scena segue la partita in tempo reale e non usa immagini o animazioni registrate.

1. **Attivare o nascondere.** Usa la casella **Mostra anteprima del banco** sotto il turno, oppure il selettore **Vista** in alto: **Classica** (solo scacchiera), **Digitale + Robot 3D** (anteprima nella colonna destra, predefinita) o **Robot 3D esteso** (colonna centrale dedicata). Cambiare vista non interrompe la partita. Se la pagina è troppo stretta per tre colonne, la vista estesa ingrandisce l’anteprima nella colonna destra.
2. **Configurazione.** Il selettore del pannello mostra Desktop originale, Desktop Laterale 50 cm, Overhead Full 3D Printed oppure Overhead Hybrid ed è lo stesso di Simulatore 3D, Hardware e web locale. Durante un movimento è bloccato.
3. **Vista.** Le icone sotto la scena impostano prospettiva o vista dall’alto, ruotano di 45°, regolano lo zoom e ripristinano l’inquadratura. Puoi anche trascinare nella scena.
4. **Movimento.** Pausa, arresto e **Ripeti ultimo** agiscono sul banco virtuale. Il replay ripercorre le pose già calcolate dell’ultimo movimento e non cambia la partita. Dopo un errore di pianificazione compare il messaggio in rosso e la mossa non viene registrata. Per proseguire scegli **Continua solo in digitale**, **Ripristina** per riprovare dall’ultima posizione confermata oppure **Nuova partita**. **Nuova partita** e **Apri…** funzionano anche durante una verifica lunga della traiettoria: dopo la conferma interrompono il calcolo e ripartono dalla posizione iniziale.
5. **Altri comandi.** Il pulsante con i quattro angoli passa tra vista estesa e colonna. L’icona del braccio apre il **Simulatore 3D** completo. Il passaggio del mouse sulle coordinate mostra il margine articolare minimo della traiettoria.

La vista scelta e le dimensioni dei divisori vengono salvate automaticamente. In **Impostazioni → Generale**, **Mostra l’anteprima 3D a ogni nuova partita simulata** la riattiva a ogni **Nuova partita**. Nelle partite solo digitali l’anteprima non è disponibile e non calcola cinematica. In **Concentrazione** l’anteprima resta visibile.

Nella partita Lichess la scheda **Banco 3D**, accanto a **Mosse**, mostra la posizione confermata dal server sulla configurazione attiva, con il braccio fermo in posizione di servizio. Non suggerisce mosse, non avvia Stockfish e non muove il robot reale: la replica fisica resta disabilitata fino al collaudo hardware.

## Archivio partite

Il gruppo **Archivio** (0.4.8) raccoglie l'elenco delle partite archiviate con filtri e riproduzione, le
statistiche con grafici adattati al tema, i profili giocatori e le importazioni con il backup del database. La
Dashboard mostra il riepilogo dell'archivio. Durante una partita online le quattro pagine sono bloccate dal Fair
Play. [Guida all'archivio](../archivio/GAME_ARCHIVE.md)

## Aspetto e preferenze

In **Impostazioni → Aspetto** trovi **Scuro · Ardesia** (predefinito), **Scuro · Verde**, **Chiaro** e **Alto contrasto**. In **Impostazioni → Scacchiera** puoi scegliere **Legno**, **Classico**, **Blu moderno**, **Verde** e **Alto contrasto**, mostrare le coordinate e l’ultima mossa, e regolare la dimensione utile dal 70% al 100%. Le preferenze di aspetto vengono salvate automaticamente in `.local/settings.json`. Se il file non è leggibile, l'avvio usa i valori predefiniti e ne conserva una copia `settings.illeggibile-AAAAMMGG-HHMMSS.json` nella stessa cartella, indicata nella barra di stato: i profili robotici e le calibrazioni salvati si recuperano da lì. Le schede **Webcam e visione**, **Motore** e **Altre sezioni** raccolgono le impostazioni collegate e i rimandi ai pannelli dedicati.

La partita locale assistita apre **Posizione confermata** in Visione AI. **Scacchiera riconosciuta** mostra la lettura ottica. Puoi regolare il divisore o chiudere l’anteprima. In Lichess, la scheda **Webcam** conserva proposta, conferma manuale, ripetizione dell’acquisizione e passaggio esplicito al digitale. L’anteprima si apre in una finestra ridimensionabile. [Partita fisica locale](../robotica/PHYSICAL_CHESS_MODE.md) · [Lichess e webcam](../common/ONLINE_MULTIPLAYER.md)

In **Simulatore 3D**, il selettore sopra la scena presenta Desktop originale, Desktop Laterale 50 cm, Overhead Full 3D Printed e Overhead Hybrid. Espandi le sezioni della colonna destra per articolazioni, pinza, XYZ, visualizzazione, ripristino e ciclo ottico. In **Diagnostica**, espandi **Controlli tecnici della visione** per le opzioni avanzate.

## Schermate acquisite

Le immagini provengono da finestre Qt native di Windows. Le mosse, gli account di prova e i fotogrammi mostrati sono sintetici.

- [Dashboard](screenshots/01-dashboard.png) · [Partita locale](screenshots/02-partita-locale.png) · [Lobby Lichess](screenshots/03-lobby-lichess.png) · [Partita Lichess simulata](screenshots/04-partita-online.png)
- [Partita fisica locale](screenshots/05-partita-fisica.png) · [Allenatore AI](screenshots/06-allenatore.png) · [Simulatore 3D](screenshots/07-simulatore.png) · [Visione AI](screenshots/08-visione.png)
- [Impostazioni](screenshots/09-impostazioni.png) · [Concentrazione](screenshots/10-concentrazione.png) · [Tema chiaro](screenshots/11-tema-chiaro.png) · [Tema ad alto contrasto](screenshots/12-tema-alto-contrasto.png)
- [Hardware](screenshots/13-hardware.png) · [Inventario](screenshots/14-inventario.png) · [Assistente vocale](screenshots/15-assistente-vocale.png) · [Teach & Playback](screenshots/16-teach-playback.png) · [Calibrazione guidata](screenshots/17-calibrazione-guidata.png) · [Diagnostica robot](screenshots/18-diagnostica-robot.png)
- [Diagnostica dell’applicazione](screenshots/19-diagnostica.png)
- Analisi completa, dati sintetici (0.4.9): [Riepilogo](screenshots/analisi/analisi-riepilogo-scuro.png) · [Mossa](screenshots/analisi/analisi-mossa-scuro.png) · [Variante](screenshots/analisi/analisi-variante-scuro.png) · [Riprova la mossa](screenshots/analisi/analisi-riprova-scuro.png) · [Coda](screenshots/analisi/analisi-coda-scuro.png) · [Archivio](screenshots/analisi/analisi-archivio-scuro.png) · [Impostazioni](screenshots/analisi/analisi-impostazioni-scuro.png) · [Fair Play](screenshots/analisi/analisi-fair-play-scuro.png) · [Riepilogo, tema chiaro](screenshots/analisi/analisi-riepilogo-chiaro.png) · [Mossa, tema chiaro](screenshots/analisi/analisi-mossa-chiaro.png) · [Riepilogo, alto contrasto](screenshots/analisi/analisi-riepilogo-alto-contrasto.png) · [Mossa, alto contrasto](screenshots/analisi/analisi-mossa-alto-contrasto.png)
- Grafica e animazioni, dati sintetici (0.4.9.dev2): [Partita 2D](screenshots/grafica/grafica-partita-2d.png) · [Partita 3D](screenshots/grafica/grafica-partita-3d.png) · [3D, Nero in basso](screenshots/grafica/grafica-partita-3d-nero.png) · [3D con anteprima del banco](screenshots/grafica/grafica-partita-3d-robot.png) · [Impostazioni](screenshots/grafica/grafica-impostazioni.png) · [3D, tema chiaro](screenshots/grafica/grafica-partita-3d-chiaro.png) · [3D, alto contrasto](screenshots/grafica/grafica-partita-3d-alto-contrasto.png) · [Palette 2D](screenshots/grafica/grafica-palette-2d.png) · [Palette 3D](screenshots/grafica/grafica-palette-3d.png) · [Animazione del cavallo, 3D](screenshots/grafica/grafica-animazione-cavallo-3d.png) · [Arrocco, 2D](screenshots/grafica/grafica-animazione-arrocco-2d.png) · [Cattura, 3D](screenshots/grafica/grafica-animazione-cattura-3d.png)
- Modalità di gioco e difficoltà Elo, dati sintetici (0.4.9.dev1): [Nuova partita, senza robot](screenshots/modalita/modalita-nuova-partita-senza-robot.png) · [Con robot](screenshots/modalita/modalita-nuova-partita-con-robot.png) · [Elenco dei livelli](screenshots/modalita/modalita-difficolta-elenco.png) · [Personalizzato](screenshots/modalita/modalita-difficolta-personalizzata.png) · [Partita digitale](screenshots/modalita/modalita-partita-digitale.png) · [Partita con robot](screenshots/modalita/modalita-partita-robot.png) · [Statistiche per livello](screenshots/modalita/modalita-statistiche-difficolta.png) · [Nuova partita, tema chiaro](screenshots/modalita/modalita-nuova-partita-chiaro.png)
- Archivio partite, dati sintetici (0.4.8): [Dashboard](screenshots/archivio/archivio-dashboard-scuro.png) · [Le mie partite](screenshots/archivio/archivio-partite-scuro.png) · [Riproduzione](screenshots/archivio/archivio-riproduzione-scuro.png) · [Statistiche](screenshots/archivio/archivio-statistiche-scuro.png) · [Profili](screenshots/archivio/archivio-profili-scuro.png) · [Importa](screenshots/archivio/archivio-importa-scuro.png) · [Le mie partite, tema chiaro](screenshots/archivio/archivio-partite-chiaro.png) · [Statistiche, tema chiaro](screenshots/archivio/archivio-statistiche-chiaro.png) · [Le mie partite, alto contrasto](screenshots/archivio/archivio-partite-alto-contrasto.png) · [Statistiche, alto contrasto](screenshots/archivio/archivio-statistiche-alto-contrasto.png)
- Anteprima 3D: [Digitale + Robot 3D](screenshots/20-partita-anteprima-3d.png) · [Classica](screenshots/21-partita-classica.png) · [Robot 3D esteso](screenshots/22-anteprima-estesa.png) · [Desktop originale](screenshots/23-configurazione-desktop.png) · [Desktop Laterale 50 cm](screenshots/24-configurazione-desktop-laterale.png) · [Overhead Printed](screenshots/25-configurazione-overhead-printed.png) · [Overhead Hybrid](screenshots/26-configurazione-overhead-hybrid.png) · [Cattura in movimento](screenshots/27-movimento-simulato.png) · [Replay virtuale](screenshots/28-replay-virtuale.png) · [Traiettoria non disponibile](screenshots/29-traiettoria-non-disponibile.png) · [Lichess, Banco 3D](screenshots/30-online-banco-3d.png)

[Sistema grafico](DESIGN_SYSTEM.md) · [Rapporto delle verifiche](../prove/TEST_REPORT.md)
