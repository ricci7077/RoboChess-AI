# Copertura del Desktop Laterale 50 cm · 9 dicembre 2026

Resoconto dell'attività TASK-002 (DESKTOP-004E), svolta sul branch `codex/desktop-lateral-copertura` dalla base `03c6eee`. Ambito DESKTOP, con modifiche CORE limitate ai rami attivi nella configurazione Laterale. Tutte le prove sono offline, in simulazione e con dati sintetici. Nessun accesso a robot, porte seriali, Wi-Fi o webcam. Nessuna installazione, firmware, pubblicazione o servizio a pagamento.

**Obiettivo.** Con il profilo `DESKTOP_LATERAL_500` il braccio deve spostare tutti i pezzi su tutta la scacchiera e nei depositi per ogni mossa legale. Il conteggio vale solo se la mossa è applicabile davvero, rispettando cinematica del RoArm-M3-S, inclinazione della presa, ingombri e margini per la ripetibilità di ±5 mm. L'inventario è quello dei 32 originali, comprese catture, arrocchi, en passant e promozioni con recupero dal deposito.

**Esito.** Tutte le mosse raggiungibili riescono in simulazione, senza timeout: 856/856 trasferimenti singoli, 103/103 casi speciali e 1483/1483 mosse di partita. **Il 100 % non è raggiungibile con un montaggio laterale su una scacchiera da 500 mm.** Il montaggio nominale prende in verticale 32/64 caselle con tutti i tipi e 30/30 depositi. Nessuna variante provata supera 38/64 caselle. [Rapporto tecnico](../hardware/desktop/lateral_500/COPERTURA.md) · [Esiti per caso](../hardware/desktop/lateral_500/COPERTURA.json)

## Ambiente

| Voce | Valore |
|---|---|
| Sistema | Windows 11 Pro 10.0.26300 x64 |
| Python e Qt | Python 3.14.8 (zlib-ng), PySide6 / Qt 6.12.1, pytest 9.2.0 |
| Non disponibili | Stockfish, CadQuery, SciPy, modello Vosk. Niente partite con il motore |
| Parallelismo | Campagne con 16–20 processi e checkpoint in `.local/lateral_coverage/` |

## Svolgimento

1. **Preparazione.** Branch dedicato, voce TASK-002 nel registro e regressione di partenza: 572 superati, 2 falliti per BUG-013, 18 saltati. BUG-003 non osservato.
2. **Fase 1, campagna.** Nuovo `scripts/check_lateral_coverage.py`. È deterministico, riprende dal checkpoint, ha un budget di 30 s per mossa e passa da `Session.prepare_robot` e `resolve_move`, come il programma. Copre i livelli A (pose statiche), R (casi storici 4C), B (trasferimenti singoli), C (casi speciali), D (20 partite con seme fisso) ed E (robustezza). Registra per ogni caso mossa, FEN, fase, XYZ, J1–J6, categoria e tempo.
3. **Fase 2, difetti del pianificatore.** Ricostruzione dei casi falliti, prima i test e poi le correzioni descritte più sotto.
4. **Fase 3, limiti geometrici.** Analisi delle due famiglie articolari e confronto di varianti di montaggio come profili separati, in `scripts/survey_lateral_variants.py`. Geometria nominale e `draw_lateral_500.py` invariati.
5. **Fase 4, robustezza e collaudo.** Livello E su ogni piano accettato, cinematica dei piani (salti, velocità dei giunti, inclinazione del pezzo in presa) e procedura di collaudo supervisionato con verbale, non eseguita. [Procedura](../hardware/desktop/lateral_500/COLLAUDO.md)
6. **Fase 5, regressione.** Suite completa, rigioco delle campagne Desktop e Overhead registrate, trasferimenti Hybrid e V42-01.

## Analisi della geometria

- **La presa deve essere verticale.** Il pezzo agganciato non può essere inclinato al contatto: con qualsiasi inclinazione il bordo del pezzo entra nella superficie.
- **Due famiglie di soluzioni.** Il braccio arriva a una casella in due modi. Nella famiglia diretta la base è rivolta verso il bersaglio. Nell'altra la base è ruotata di 180° e il braccio lavora all'indietro.
- **La famiglia ruotata è isolata.** Sotto il soffitto di 260 mm si collega alla quota di crociera solo vicino all'asse e a piena estensione. Le prese verticali di d1, d2, d7, d8 e c4/c5, per il re anche d3, d6, e1 ed e8, esistono solo in quella famiglia e non si raggiungono con un movimento continuo.
- **Portata verticale.** La famiglia diretta arriva a 337,7 mm dall'asse per i pezzi bassi e a 328,7 mm per il re. Le colonne a e b sono oltre la portata con ogni montaggio laterale: da qualsiasi posizione della base fuori dalla tavola il centro più lontano dista almeno 487 mm.
- **Categorie geometriche.** «Estensione» indica una casella oltre la portata. «Inclinazione» indica che resterebbe solo una presa inclinata o con la base ruotata.

## Correzioni

| Difetto | Correzione | Commit |
|---|---|---|
| Il re non si poteva prendere: con la presa a 35 mm il corpo della pinza, che inizia 39,94 mm sopra il TCP, entrava nel re alto 95 mm | Presa del re a 60 mm, con margine anche a ±3 mm. La quota di crociera sale da 135 a 158 mm, come richiede la validazione del profilo | `31aa3fe` |
| Il fascio di ricerca conserva un solo candidato per campione e scartava sequenze esistenti | Ricerca a strati, solo per il Laterale e solo dopo un fallimento del fascio. Stessi campioni, stessi controlli di posa e interpolazione, stesso limite di 0,55 rad. Sopra una colonna di contatto la base resta ferma | `31aa3fe` |
| Le prese fuori portata venivano scoperte dopo fino a 48 s di ricerca e risultavano timeout | Verifica geometrica preventiva in `resolve_move`, solo per il Laterale. Rifiuto in circa 4 ms con casella, pezzo in italiano e causa | `31aa3fe` |
| Lo script di campagna non provava i due ordini dopo un arrocco riuscito | La sessione gioca su una copia della scacchiera del caso. Il test fallisce senza la correzione | `d00a131` |

Restano invariati incremento massimo, tolleranza di continuità, inclinazione massima di 15°, margine di 3 mm, raggi e altezze dei pezzi, raggi dei link: li controlla `test_safety_parameters_are_unchanged`. L'unica asserzione esistente modificata è la quota di Home in `tests/test_lateral_configuration.py`, da 135 a 158 mm.

## Risultati

| Livello | Prima (`03c6eee`) | Dopo |
|---|---|---|
| A · caselle con tutti i tipi | 0/64 | 32/64 |
| A · depositi con tutti i tipi | 30/30 | 30/30 |
| R · casi storici 4C | 8/12 | 9/12 (9/9 raggiungibili) |
| B · trasferimenti singoli | 672/1004 raggiungibili, 5 timeout | 856/856, 0 timeout |
| C · casi speciali | 26/126 raggiungibili, 1 timeout | 103/103, 0 timeout |
| D · mosse di 20 partite | 746/1807 raggiungibili, 62 timeout | 1483/1483, 0 timeout |
| E · piani robusti | B 467/672, C 0/24, D 552/746 | B 567/856, C 0/101, D 1134/1483 |

Nessun caso riuscito prima fallisce dopo nei livelli R, B, C e D. Nel livello A le 40 pose verticali con la base ruotata passano da riuscite a «inclinazione». Nessuna mossa su quelle caselle era mai riuscita. Nel livello C riescono 16/28 en passant, 32/64 promozioni, 32/64 promozioni con cattura, 21/60 catture per coppia e 2/2 casi in modalità digitale. I 4 arrocchi sono esclusi perché il re in e1 ed e8 non si prende in verticale.

**Robustezza.** Il margine di collisione di 3 mm è inferiore alla ripetibilità dichiarata di ±5 mm. Le cause principali dei piani non robusti:

- **Tavola 2 mm più bassa.** Il pezzo è preso 2 mm più in alto e viene premuto nel vassoio.
- **Base ruotata di ±1°.** Ai bordi il TCP si sposta di 5–6 mm, contro 5 mm di gioco fra le ganasce e il re.
- **Ganasce aperte lungo la fila del vassoio.** Con il passo di 40 mm toccano il vicino quando la base si sposta di 5 mm o i pezzi di 3 mm.

**Cinematica dei piani.**

- **Salti articolari.** Il salto massimo fra campioni è 0,54 rad.
- **Velocità dei giunti.** A 220 mm/s i giunti arrivano a 15,4 rad/s. La velocità dei servo non è modellata e va confrontata con la scheda ST3215.
- **Inclinazione del pezzo in presa.** Nei transiti alti il pezzo si inclina fino a 40°, per una regola comune già esistente.

## Varianti di montaggio

| Variante | Caselle con tutti i tipi | Depositi |
|---|---:|---:|
| Nominale, asse a 50 mm dal bordo | 32 | 30 |
| Asse a 46 / 65 mm | 34 / 30 | 30 |
| Rialzo della sola base di 50 o 95 mm | 38 | 24 |
| Base e vassoi su un rialzo di 50 mm | 38 | 30 |
| Base spostata lungo il lato o ruotata di 30° | 30–32 | 21–28, ingombri in collisione |
| Caselle da 36 mm, scacchiera da 348 mm | 54 | — |

Sulla variante con base e vassoi su un rialzo di 50 mm:

- **Trasferimenti singoli.** B 935/938, con 3 timeout non analizzati.
- **Casi speciali.** C 115/115. L'arrocco corto riesce con i due ordini, l'arrocco lungo resta escluso.
- **Inclinazione del pezzo.** Nei transiti arriva fino a 65°.

**Raccomandazione.** Per la partita robotizzata completa serve il braccio più vicino al centro (Overhead o Desktop originale). Se si mantiene il Laterale, la variante più utile è quella con base e vassoi su un rialzo di 50 mm. [Dati delle varianti](../hardware/desktop/lateral_500/VARIANTI.json)

## Regressione

| Prova | Esito |
|---|---|
| Suite completa finale | **581 superati, 2 falliti, 18 saltati** in 339 s. Falliti: i due test 3MF di BUG-013. Nove test nuovi |
| Desktop originale, rigioco di `robotics-043-campaign.json.gz` | 20/20 scenari identici ai dati registrati |
| Overhead, rigioco di `overhead-043-campaign.json.gz` | 20/20 scenari identici ai dati registrati |
| Overhead Hybrid, `check_hybrid_transfers.py` | 8/8, uguale su `03c6eee`. Osservazione annotata in BUG-001, voce non chiusa |
| V42-01 e8c8 | Superato |

Il tag `baseline-desktop-0.4.3` non esiste né in locale né sul remoto, quindi il confronto Desktop usa la campagna registrata. `hardware_survey.py` non comprende il Laterale e non è stato rieseguito.

## Incidenti durante il lavoro

- **Accenti corrotti nello script.** Una scrittura da PowerShell aveva codificato due volte gli accenti dello script di campagna, e i rifiuti per continuità risultavano difetti del pianificatore. Il file è stato riparato, la campagna «dopo» rieseguita e la classificazione «prima» ricalcolata dal checkpoint. Gli esiti non cambiano.
- **Rapporto P01 sovrascritto.** `check_hybrid_transfers.py` riscrive il rapporto versionato P01. Il file è stato ripristinato e il nuovo esito conservato solo in locale.
- **Test dei link.** Una prima regressione completa è fallita sul test dei link, perché era partita prima della creazione di COPERTURA.md. La regressione finale è pulita.

## File

| File | Contenuto |
|---|---|
| `robochess/robotics/lateral.py` | Presa e altezza del re, quota di crociera, `grasp_reach` e note in italiano |
| `robochess/articulated.py` | Ricerca a strati per il Laterale |
| `robochess/session.py` | Rifiuto immediato delle prese fuori portata |
| `scripts/check_lateral_coverage.py` | Campagna A–E |
| `scripts/survey_lateral_variants.py` | Confronto delle varianti |
| `tests/test_lateral_coverage.py` | Nove test di regressione |
| `hardware/desktop/lateral_500/` | COPERTURA.md e .json, VARIANTI.json, COLLAUDO.md, nota in FATTIBILITA.md |
| `docs/` | Registro, attività DESKTOP-004E, stato, prove, limiti, compatibilità, indice delle campagne |

## Decisioni aperte

TASK-002 resta «In corso». Le scelte seguenti cambiano la geometria nominale o il comportamento al contatto e richiedono l'approvazione dell'utilizzatore:

1. adottare la variante con base e vassoi su un rialzo di 50 mm, con il nuovo disegno;
2. rilasciare i pezzi qualche millimetro sopra la superficie;
3. aprire le ganasce in diagonale nei vassoi, dove il passo vale 56,6 mm;
4. alzare il soffitto dello spazio di lavoro oltre 260 mm per la famiglia con base ruotata. È un'ipotesi non verificata.

Il collaudo fisico dipende da M11-01 e dal verbale supervisionato.
