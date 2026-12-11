# Profili e statistiche

## Profili giocatori

- Un **profilo locale** raggruppa le tue partite e i tuoi nomi utente pubblici. Non è un account autenticato:
  nell'archivio non ci sono password, token o cookie.
- Pagina **Profili giocatori**: crea, rinomina, imposta come attivo, elimina (le partite restano, senza profilo),
  collega o scollega nomi utente Lichess e Chess.com (lettere, cifre, `_`, `-`, massimo 40 caratteri).
- Il profilo attivo riceve le nuove partite locali. Le partite online e importate sono associate a un profilo solo
  se **uno solo** dei due giocatori corrisponde a un nome utente collegato; al collegamento di un nuovo nome, le
  partite già archiviate vengono associate con la stessa regola. In caso di ambiguità la partita resta senza
  profilo e si può associare a mano (**Associa al profilo…**).

## Regole di calcolo

- Le percentuali usano solo le partite **concluse con esito attribuibile** al profilo (colore noto). Partite
  annullate, interrotte, in corso o senza colore sono escluse e contate a parte.
- Ogni valore riporta il numero di partite su cui è calcolato; sotto 10 partite compare l'avviso di campione ridotto.
- Le statistiche seguono gli stessi filtri dell'elenco e sono calcolate nel thread dell'archivio, in una sola
  lettura coerente.
- Nessuna valutazione inventata: nessun «punteggio di accuratezza», nessuna apertura dichiarata migliore o peggiore.

## Pagina Statistiche

| Sezione | Contenuto |
|---|---|
| Riquadri | partite selezionate, con esito valido, vittorie, patte, sconfitte (con percentuali), mosse medie |
| Grafici | risultati per colore, provenienza, modalità, cadenza; partite per mese (ultimi 24 mesi con partite) |
| Rating | serie separate per piattaforma, account e cadenza: iniziale, finale, variazione, massimo, minimo, partite |
| Aperture | ECO, nome, partite, esito per Bianco e Nero; doppio clic apre l'elenco filtrato per quell'apertura |
| Stockfish | risultati per livello di abilità (0–20): un livello non è un rating |
| Online | risultati contro avversari umani su Lichess e Chess.com |
| Per anno | partite ed esiti per anno |

I grafici sono disegnati con QPainter (nessuna libreria aggiuntiva), usano i colori del tema attivo, scrivono i
valori anche come testo e restano leggibili nei temi Chiaro e Alto contrasto.

## Rating

- Solo rating forniti dalle piattaforme nelle partite (rating **prima** della partita e variazione, se presente);
  nessuna ricostruzione o interpolazione. Ogni serie riporta l'origine «Rating riportati nelle partite».
- Le serie sono separate per piattaforma, account e cadenza: i rating Lichess e Chess.com non si confrontano.
- Il rating attuale del profilo Chess.com non viene importato: si usano i valori delle singole partite.

## Aperture

- Classificazione per posizione con il dataset ECO di [lichess-org/chess-openings](https://github.com/lichess-org/chess-openings)
  (licenza CC0), versione fissata al commit `48a8c0e733facfdc9a3723fe882e51ec28014074`, 3 865 posizioni.
  Provenienza, licenza, data del commit, data di recupero (11 dicembre 2026) e impronte SHA-256 in
  [`robochess/data/eco_openings.json`](../../robochess/data/eco_openings.json); verifica con
  `python -m scripts.eco_dataset verify`.
- La classificazione usa la posizione (EPD) e quindi riconosce le trasposizioni: vale la posizione catalogata più
  profonda raggiunta. Le partite Lichess usano l'apertura fornita da Lichess (fonte «piattaforma»).
- Le partite senza corrispondenza mostrano «Apertura non identificata».

## Lettura vocale

**Leggi riepilogo** pronuncia il numero di partite, le partite con esito valido, vittorie, patte e sconfitte e la
percentuale di vittorie; bloccato durante il Fair Play.
