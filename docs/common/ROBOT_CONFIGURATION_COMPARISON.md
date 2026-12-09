# Confronto configurazioni robotiche

Per il confronto fra Desktop originale, Desktop Laterale 50 cm e Overhead Hybrid P01 consulta il [rapporto Fase 4C con pianta quotata](../../hardware/desktop/lateral_500/FATTIBILITA.md).

I dati rappresentano simulazioni riprodotte con i rispettivi profili. Lo storico Desktop usa scacchiere e scenari differenti. Le campagne di partita adottano limiti rispettivamente di 14 e 12 semimosse e il confronto indica la copertura delle prove disponibili.

| Indicatore | DESKTOP | OVERHEAD |
|---|---|---|
| Versione profilo | 0.4.3.dev0 · riferimento variante 35 mm | 0.4.3.dev1 · riferimento 575 mm |
| Scacchiera | 302 × 302 mm, caselle 35 mm | 500 × 500 mm, caselle 55 mm |
| Origine del montaggio | Ovest, −38 / 151 / −35 mm, imbardata −15° | Centro, 250 / 250 / 575 mm, capovolto |
| Caselle statiche per tutti i tipi | 44/64 | 64/64 |
| Sequenze affollate complete | 36/64 | 0/64 con tutti i tipi |
| Caselle con almeno un tipo riuscito | Vedi dati per casella Desktop | 64/64, con fino a tre deviazioni |
| Depositi bidirezionali | 16/30 | 0/30 con fino a tre deviazioni |
| Partite o scenari simulati | 20, di cui due terminati per regola | 20, tutti interrotti al preflight |
| Movimentazioni riuscite e richieste | 238/246 | 47/84 |
| Tempo medio delle mosse riuscite | Vedi rapporto della campagna Desktop | 1,54 s |
| Arresti e collisioni | 8 arresti di preflight su 20 scenari | 20 arresti di preflight su 20, soprattutto per continuità articolare |
| Test specifici superati / falliti | 98 / 0 | 6 / 0 |
| Ultimo collaudo software | Windows, riferimento 0.4.3.dev0 e regressione comune | Windows, 0.4.3.dev1, solo simulazione |
| Validazione fisica | Da eseguire | Da verificare anche idoneità del montaggio invertito |

I test di questa anteprima riguardano software, scena virtuale e interfacce. I dati dei due banchi sono disponibili nei rapporti separati. [Desktop](../desktop/DESKTOP_TEST_REPORT.md) · [Overhead](../overhead/OVERHEAD_TEST_REPORT.md) · [Suite completa](../prove/TEST_REPORT.md)
