# Cronologia

## Sviluppo in corso

- Documentata la ripresa dello sviluppo su più PC e in Codex Cloud, con `main` come base comune e i tag esistenti come riferimenti di rilascio.
- Estese le esclusioni Git per credenziali, database, configurazioni locali, cache e file generati.

## 0.4.1

- Webcam attivata dall'utente con selezione del dispositivo e dei backend Windows. Acquisizione continua, anteprima e analisi asincrona dell'ultimo fotogramma.
- Calibrazione live automatica e manuale, verifica dell'allineamento, campioni per tipo e riapertura dell'ultimo profilo.
- Scacchiera osservata e riconoscimento libero con esportazione FEN. Vista dei tipi riconosciuti e dedotti, caselle incerte e prestazioni misurate.
- Partita fisica contro Stockfish con replica manuale verificata, 32 originali, salvataggio della risposta pendente e risincronizzazione.

## 0.4.0

- Camera virtuale 3D, regolazione ottica e sorgenti locali, calibrazione orientata e correzione della distorsione.
- Riconoscimento di occupazione, colore e tipo disponibile. Verifica temporale, occlusioni, vassoi, valutazione sintetica e indice per fotografie reali.
- Ciclo autonomo in simulazione con Stockfish, verifica ottica prima e dopo lo spostamento, conferma e recupero espliciti.
- Visione AI con doppia anteprima e diagnostica. Rapporti aggiornati per telecamera e postazione.

## 0.3.0

- Inventario persistente dei 32 originali, due vassoi condivisi, promozioni tramite pezzi catturati e modalità di partita digitale.
- Ricerca di passaggi alternativi, collisioni di base, dita e pezzo trasportato, verifica del movimento prima dell'esecuzione.
- Configuratore numerico, classifica dei montaggi, mappe delle caselle e dei depositi, confronto bidirezionale a tre occupazioni.
- Viewport 3D comune in Partita e Simulatore 3D, diagnostica con filtri e verifica automatica UCI all'avvio.

## 0.2.0

- Viewport 3D interattivo di banco, braccio, pinza, Staunton, catture e riserva.
- Profilo meccanico configurabile, posa della base, piano di lavoro e preflight dei giunti. Controlli di pausa, singola fase, Home, XYZ, giunti e pinza.
- Campagna di raggiungibilità delle 64 caselle e 56 siti di deposito, mappe, confronto dei montaggi e rapporto d’acquisto.
- Dashboard, diagnostica, calibrazione, preferenze, colori e partite fra motori, abilità Stockfish, orologio e PGN.
- Sovrapposizioni OpenCV, verifica delle caselle incerte e compensazione limitata della luminanza.
- Stockfish, preflight della partita e analisi hardware gestiti in background. Arresto con annullamento dei calcoli e rifiuto di esiti obsoleti.

## 0.1.0

Primo rilascio locale con gioco, archivi, Stockfish, visione sintetica, simulazione cinematica e protocollo RoArm su trasporti simulati. Riferimento Git `v0.1.0`.
