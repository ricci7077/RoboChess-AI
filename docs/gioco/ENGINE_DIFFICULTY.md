# Difficoltà Elo di Stockfish · RoboChess AI 0.4.9.dev1

Codice: `robochess/difficulty.py` (livelli, validazione, riduzione sperimentale) e `robochess/engine.py`
(`engine_capabilities`, `strength_options`, `best_move`). Limiti e cautele: [ELO_LIMITATIONS.md](ELO_LIMITATIONS.md).

## Livelli

| Livello | Elo obiettivo | Tipo | Come si ottiene |
|---|---|---|---|
| Primi passi | ~800 | sperimentale, indicativo | riduzione controllata (sotto) |
| Principiante | ~1000 | sperimentale, indicativo | riduzione controllata |
| Principiante avanzato | ~1200 | sperimentale, indicativo | riduzione controllata |
| Giocatore occasionale | 1400 | nativo | `UCI_LimitStrength=true`, `UCI_Elo=1400` |
| Intermedio (predefinito) | 1600 | nativo | `UCI_Elo=1600` |
| Intermedio avanzato | 1800 | nativo | `UCI_Elo=1800` |
| Esperto | 2000 | nativo | `UCI_Elo=2000` |
| Avanzato | 2200 | nativo | `UCI_Elo=2200` |
| Molto avanzato | 2400 | nativo | `UCI_Elo=2400` |
| Maestro | 2600 | nativo | `UCI_Elo=2600` |
| Grande maestro | 2800 | nativo | `UCI_Elo=2800` |
| Super esperto | 3190 | nativo | `UCI_Elo=3190` (massimo limitato dichiarato) |
| Stockfish al massimo | — («Forza non limitata») | non limitato | `UCI_LimitStrength=false`, `Skill Level=20` |
| Personalizzato | 800–massimo nativo | nativo o sperimentale secondo il valore | cursore e campo numerico |

L'intervallo nativo non è scritto nel codice come verità: `engine_capabilities` lo legge dalle opzioni UCI del
motore installato (minimo e massimo di `UCI_Elo`), con cache per percorso, data e dimensione dell'eseguibile, e
dentro `fair_play.calculation`. Stockfish 19 di questa postazione dichiara **1320–3190**. Un livello fuori
dall'intervallo dichiarato è disattivato nell'elenco con una spiegazione; se il motore non dichiara `UCI_Elo`,
restano solo «Stockfish al massimo» e, se dichiara `MultiPV`, i livelli sperimentali.

## Validazione del valore personalizzato

`resolve(level, custom_elo, caps)` accetta solo interi nell'intervallo 800–massimo nativo; ogni altro valore
solleva `DifficultyError` con un messaggio in italiano. Nessun valore viene sostituito in silenzio con il limite
più vicino; `strength_options` rifiuta di nuovo, prima di aprire la ricerca, un Elo nativo fuori intervallo.

## Riduzione sperimentale sotto il minimo nativo

Stockfish non scende sotto 1320. Per 800–1319 RoboChess:

1. chiede a Stockfish a **forza piena** (`UCI_LimitStrength=false`) un'analisi MultiPV a profondità limitata;
2. gioca la mossa migliore con probabilità *p*; altrimenti sceglie fra le altre varianti la cui perdita rispetto
   alla migliore non supera il tetto, con peso `1 / (1 + perdita/100)`;
3. usa un generatore `random.Random` con seme della partita (`engine_seed`, salvato nelle impostazioni della
   partita e nell'archivio) e numero della semimossa: la stessa partita, ripetuta, sceglie le stesse mosse.

| Ancora | Varianti (MultiPV) | Profondità | Perdita massima | *p* migliore |
|---|---|---|---|---|
| 800 | 8 | 4 | 400 cp | 0,25 |
| 1000 | 6 | 6 | 250 cp | 0,40 |
| 1200 | 5 | 8 | 150 cp | 0,55 |
| 1320 | 4 | 10 | 100 cp | 0,65 |

I valori intermedi si interpolano linearmente. Le mosse sono sempre legali (scelte fra le varianti del motore);
le promozioni passano senza vincoli di inventario. Il livello è dichiarato **indicativo e sperimentale** ovunque:
nella finestra, nel pannello della partita, nell'archivio e nelle statistiche.

## Isolamento

- Ogni risposta della partita apre un processo Stockfish proprio (`best_move`) con `Threads=1` e `Hash=16`.
- Allenatore e analisi completa usano processi distinti e impostano esplicitamente la forza piena
  (`full_strength_options`), anche se la difficoltà della partita non potrebbe comunque raggiungerli.
- Le prove con il motore UCI simulato (`tests/uci_double.py`) leggono le opzioni effettivamente attive al
  comando `go`, perché python-chess non reinvia le opzioni già al valore predefinito.

## Cambio di livello durante la partita

Il pulsante **Livello…** chiede conferma; il nuovo livello vale dalla ricerca successiva (una ricerca già in
corso termina con il livello precedente). Ogni cambio è registrato in `difficulty_changes` (semimossa, da, a).
La partita diventa «a difficoltà variabile»: nell'archivio `engine_strength = 'variable'`, `engine_level =
'variable'`, `engine_elo` vuoto; i livelli attraversati restano in `extra.engine.changes`.

## Compatibilità

- Salvataggi e preferenze con `skill` 0–20 restano validi: `Strength.legacy(skill)` mostra
  «Abilità N/20 (impostazione precedente)» senza Elo; l'abilità 20 corrisponde a «Stockfish al massimo».
- Le chiamate di `best_move` con un intero conservano il comportamento precedente (`Skill Level`).

## Archivio (schema 4)

Migrazione 4, non distruttiva, con copia di sicurezza prima della migrazione:

| Colonna | Contenuto |
|---|---|
| `engine_level` | chiave del livello (`intermediate`, `custom`, `maximum`, `legacy`, `variable`) |
| `engine_elo` | Elo obiettivo dell'avversario; vuoto per forza non limitata, abilità precedente e difficoltà variabile |
| `engine_strength` | `native`, `experimental`, `unlimited`, `skill`, `variable` (vincolo CHECK) |
| `robot_configuration` | configurazione del banco simulato, solo nelle partite con robot |

`extra.engine` conserva nome e versione del motore, forza, parametri di ricerca (`search_settings`: Threads,
Hash, `UCI_Elo` o MultiPV, profondità, perdita massima, probabilità), seme, cambi di livello e di modalità.
L'Elo dell'avversario **non** è mai scritto nelle colonne del rating dell'utilizzatore.

## Statistiche

Statistiche › «Contro Stockfish per livello»: partite, esiti validi, vittorie, patte, sconfitte, % di vittorie,
risultati con il Bianco e con il Nero, per ogni livello. Livelli sperimentali, nativi, forza non limitata,
difficoltà variabile e abilità precedenti restano su righe separate. Nessuna stima del rating dell'utilizzatore.
