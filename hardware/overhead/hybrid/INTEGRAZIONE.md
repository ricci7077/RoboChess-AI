# Overhead Hybrid P01 · Integrazione Fase 2

## Avvio e configurazione

Avviare dalla radice con `Avvia RoboChess.cmd` oppure con `& ./.venv/Scripts/python.exe -m robochess` in PowerShell. In **Hardware** scegliere **Sospeso — Hybrid Metal Frame**, quindi aprire **Overhead Hybrid — Configurazione e documenti** o passare alla scheda **Simulatore 3D**. **Vista web locale** apre lo stesso banco su 127.0.0.1. Nel web si possono applicare le quote, consultare la pianta del banco corrente e aprire i documenti P01. Nel desktop il comando **Apri simulatore 3D** porta alla vista prospettica e ai comandi di simulazione esistenti. [README di progetto](../../../README.md)

| Voce del selettore | Identificatore | Profilo |
|---|---|---|
| Appoggiato — Desktop | `DESKTOP` | Profilo e controlli appoggiati esistenti |
| Sospeso — Full 3D Printed | `OVERHEAD`, con alias `OVERHEAD_PRINTED` in lettura | Compatibilità con gli archivi Overhead e il configuratore stampato esistenti |
| Sospeso — Hybrid Metal Frame | `OVERHEAD_HYBRID` | Profilo P01, meccanica Hybrid e catena RoArm capovolta condivisa |

Qt e HTTP leggono e applicano lo stesso profilo attivo, con la stessa convalida. La selezione, i tre profili robotici e le opzioni della vista Hybrid vengono salvati nelle preferenze locali. L’applicazione blocca il cambio o la modifica della geometria Hybrid durante calcolo, movimento, calibrazione o una sessione robotica attiva. I profili restano distinti anche quando si ritorna a una configurazione precedente.

La quota della faccia di montaggio è selezionabile da **552,5 a 582,5 mm** con incrementi di **5 mm**. Il nominale è **567,5 mm** e l’origine cinematica nominale è **(250; 250; 566,5) mm**. I campi tavola corrispondono a X/Y del centro di a1. I campi depositi corrispondono a X/Y di C0 e C15 e traslano ciascun gruppo di tre vassoi. Il riuso del CAD mantiene le due quote dei fondi a 75 e 85 mm. La webcam virtuale ha coordinate XYZ proprie, separate dall’opzione che inserisce il braccio metallico P05 nella scena. Le opzioni degli ingombri di collisione e delle traiettorie si riflettono sulla vista 3D.

Spostare la tavola dal configuratore ripristina scala, imbardata e pendenza nominali. Gli altri cambi geometrici mantengono la calibrazione della sola tavola se la sua posa resta invariata. L’applicazione ricrea la scena dopo un cambio geometrico, rimuove le traiettorie precedenti e ricalcola la calibrazione del ciclo ottico simulato al suo avvio. Il ripristino nominale riporta profilo e vista ai valori P01. Le impostazioni e i modelli della visione fisica seguono il flusso esistente.

## Modello e controlli

Il pacchetto geometrico [hybrid_p01.json.gz](../../../robochess/robotics/data/hybrid_p01.json.gz) è derivato dall’[assieme STEP P01](step/PRELIMINARE_assieme_hybrid.step) con [lo script di estrazione](../../../scripts/export_hybrid_scene.py). Conserva i 72 solidi operativi dell’assieme. I due riferimenti del grezzo, tavola e base, sono sostituiti dagli oggetti di simulazione. La piastra e gli spessori seguono la quota selezionata e ogni gruppo di tre vassoi e sei piedistalli segue il proprio deposito. Per l’uso ordinario il simulatore carica i dati estratti senza richiedere CadQuery.

Gli ingombri metallici derivano dagli stessi solidi CAD. Le squadre a L usano celle ortogonali, le sei diagonali usano scatole orientate e gli altri componenti usano ingombri conservativi. Le sedi mantengono il fondo e il bordo del pozzetto Ø32 mm. Il controllo riutilizza le verifiche di articolazioni, pinza, inventario e pezzo in presa, incluso il controllo all’aggancio. La riproduzione verifica tutte le fasi con i campioni cartesiani, le pose intermedie articolari, la presa e il rilascio. Il controllo resta numerico a campioni e gli inviluppi metallici semplificano le cavità dei componenti.

L’opzione P05 è attiva nel nominale per rappresentare l’assieme completo. A braccio in parcheggio, la posizione ottica nominale del CAD ricade sul terminale del supporto e il controllo di linea di vista restituisce **0/4 angoli** liberi. Con il solo supporto P05 disattivato risultano **4/4 angoli** liberi nella stessa posa. Il configuratore mostra il controllo geometrico aggiornato. Il riconoscimento su immagini sintetiche conserva l’inquadratura virtuale libera, mentre l’interfaccia effettiva della webcam e la sua linea di vista con il supporto installato restano da verificare.

## Verifiche mirate dei trasferimenti

Percorsi sintetici avviati dal parcheggio `(250; 100; 250)` mm, con il telaio P01 nominale, ingombri attivi, pezzo specificato e due pezzi presenti come ostacoli. I percorsi attraversano centro e angoli e raggiungono o lasciano le piastre esterne nelle zone più vicine ai montanti. I campioni riportati sono le pose articolari conservate nella traiettoria accettata. I controlli delle pose intermedie fanno parte del preflight. [Rapporto dati e punti della traiettoria](reports/P01_TRANSFER_CHECKS.json) · [Script di riproduzione](../../../scripts/check_hybrid_transfers.py)

| Trasferimento | Pezzo | Esito finale | Campioni articolari |
|---|---|---|---:|
| d4 → e5 | Cavallo bianco | Verificato | 138 |
| d5 → e4 | Re bianco | Verificato | 122 |
| a1 → h8 | Torre bianca | Verificato | 183 |
| a8 → h1 | Donna nera | Tempo esaurito dopo 45 s | — |
| a1 → C10 | Donna bianca | Verificato | 96 |
| C10 → a1 | Donna bianca | Verificato | 109 |
| h8 → C29 | Donna nera | Verificato | 112 |
| C29 → h8 | Donna nera | Verificato | 114 |

Nel primo passaggio di sviluppo sono stati provati gli stessi otto casi, con 25 s a caso. Sei sono riusciti e due hanno esaurito il tempo. Dopo aver esteso il controllo al pezzo in presa anche al contatto di aggancio, gli otto casi sono stati ripetuti una sola volta, con 45 s a caso. Il rapporto finale contiene sette trasferimenti verificati per **874 campioni conservati** e un caso senza esito. Il timeout è indeterminato e l’esecuzione di quel percorso rimane bloccata. I test statici verificano che l’ingombro di ogni diagonale segue il suo orientamento.

I 12 test software mirati su Windows hanno coperto anche profili precedenti, preferenze, protezione del cambio, Qt, HTTP e scaricamento dell’assieme con verifica SHA-256. [Rapporto delle prove software](../../../docs/prove/TEST_REPORT.md)

Sono ancora aperti la verifica fisica del montaggio invertito, la foratura definitiva, bulloneria e ritegno, il passaggio dei cavi e la copertura cinematica in configurazioni diverse da quella nominale. Il CAD è quello della [Fase 1](README.md) e il rapporto meccanico resta il riferimento per i limiti di costruzione. [Verifiche fisiche](VERIFICHE_MECCANICHE.md)
