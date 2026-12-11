# Impostazioni «Grafica e animazioni» · 0.4.9.dev2

Percorso: **Impostazioni → Grafica e animazioni**. Le scelte valgono subito per tutte le scacchiere
dell'applicazione e si salvano da sole nelle preferenze locali.

| Impostazione | Valori | Predefinito | Effetto |
|---|---|---|---|
| Visualizzazione | 2D — Classica · 3D — Prospettica | 2D | Visualizzazione di tutte le scacchiere; la stessa del selettore **2D / 3D** della partita locale. |
| Anima i movimenti dei pezzi | sì / no | sì | Senza animazioni la mossa compare subito. |
| Velocità | Disattivate · Rapide 100 ms · Normali 200 ms · Fluide 350 ms · Personalizzate (50–1000 ms) | Normali | Durata di ogni transizione. |
| Dissolvenza dei pezzi catturati | sì / no | sì | Senza dissolvenza il pezzo catturato scompare subito. |
| Movimento ridotto | sì / no | no | Nessuno scorrimento: solo dissolvenze di 120 ms. |
| Mostra le mosse legali del pezzo selezionato | sì / no | sì | Punti e triangoli sulle destinazioni. |
| Evidenzia il re sotto scacco | sì / no | sì | Casella rossa con alone. |
| Mostra le frecce dell'Allenatore e dell'analisi | sì / no | sì | Nelle partite online classificate restano comunque nascoste (Fair Play). |
| Ombre nella vista 3D | sì / no | sì | Ombre morbide dei pezzi (non in qualità Bassa). |
| Qualità 3D | Bassa · Media · Alta | Media | Dettaglio dei pezzi, sovracampionamento e risoluzione del piano. |

Restano nella categoria **Scacchiera**, invariate: palette (Legno, Classico, Blu moderno, Verde, Alto contrasto),
dimensione utile, coordinate ed evidenziazione dell'ultima mossa. I temi dell'applicazione (Scuro · Ardesia,
Scuro · Verde, Chiaro, Alto contrasto) sono in **Aspetto**.

## Preferenze salvate

Chiave `graphics` del file delle preferenze (`.local/settings.json` o il percorso scelto all'avvio):

```json
"graphics": {"view": "2d", "animations": true, "speed": "normal", "duration_ms": 200, "captures": true,
             "reduced_motion": false, "highlight_legal": true, "highlight_check": true, "shadows": true,
             "quality": "medium", "arrows": true}
```

- Lettura **tollerante** (`GraphicsSettings.from_preferences`): chiave assente, tipo errato o valore fuori
  intervallo lasciano il predefinito di quella sola voce; le altre preferenze non cambiano.
- Le chiavi esistenti (`board_appearance`, `play_view`, ecc.) e le chiavi sconosciute restano come sono.
- Le partite salvate, l'archivio e i PGN non contengono impostazioni grafiche.
- Se la vista 3D non è disponibile, la preferenza torna a `2d` con un messaggio.
