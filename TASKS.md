# Registro attività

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
