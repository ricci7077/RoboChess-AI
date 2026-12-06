# Overhead stampato in 3D

Il candidato a quattro montanti usa tubi scatolati 76 × 76 mm, pareti da 7 mm, manicotti interni, nodi a tre vie e chiavette stampate. I moduli sono scalabili e le traverse terminano alle facce dei nodi. La tavola da 500 mm e i depositi mantengono i riferimenti Overhead. La faccia di montaggio virtuale è a 575 mm dal gioco. L'ingombro CAD è 768 × 728 × 674 mm, con spessore messo a modello di 18 mm e piedi da 5 mm. Altezza, ingombri, sezioni, lunghezza dei moduli, giochi, offset, camera, vassoi e volume di stampa sono parametrici.

| Architettura | Segmenti principali | Manicotti | Nodi | Esito |
|---|---:|---:|---:|---|
| Portale a due montanti | 9 | 6 | 2 | Confronto geometrico. Stabilità fuori piano e rinforzi da progettare |
| Quattro montanti | 29 | 18 | 6 | Candidato CAD per distribuire gli appoggi e chiudere il perimetro superiore |
| Reticolo tridimensionale | 25 + 16 diagonali | 14 manicotti e 20 sedi per perni | 6 nodi principali | CAD modulare con attacchi diagonali integrati nei montanti |

Il confronto è topologico. La scelta a quattro montanti è il punto di partenza per la verifica degli ingombri. Nodi, chiavette e moduli hanno gli stessi riferimenti delle parti CAD. La vista e il pianificatore condividono gli inviluppi conservativi, con le cavità trattate come occupate nel preflight.

Il menu Hardware di Overhead e la pagina web locale usano lo stesso profilo parametrico. Con CadQuery attivo, gli esportatori generano STEP, STL, 3MF e distinta. Il browser avvia gli export in una cartella locale e riporta il percorso. L'apertura della cartella da entrambe le interfacce passa al file manager del computer che esegue Qt.

I disegni, l'assieme e i campioni sono sperimentali. Le dime del RoArm servono al confronto sul banco. Staffa portante, ritenuta realmente indipendente, connettori e passaggio cavi devono essere convalidati prima di una proposta sospesa. [Sicurezza](OVERHEAD_SAFETY_REPORT.md) · [Struttura](OVERHEAD_STRUCTURAL_ANALYSIS.md)

## Variante alleggerita

Il candidato nervato mantiene il perimetro orizzontale e porta le travi a 94 mm di sezione. L'integrazione CAD usa nervature longitudinali, guide interne, spessore locale di 7 mm nelle sedi delle chiavette e nodi con tasche aperte. La stima è 15,02 kg contro 16,92 kg del riferimento. Il telaio a pareti piene resta nell'archivio per confronto. Il nuovo preset Qt è **Nervato sperimentale · 567,5 mm**. I medesimi parametri sono applicabili dalla vista web locale. Con CadQuery installato la vista Qt rende i solidi dell'assieme STEP. Il controllo di collisione mantiene gli inviluppi conservativi.

Il provino separato con chiavetta forata e fermo trasversale dimostra l'accoppiamento geometrico. Non è una ritenuta indipendente del robot. L'assemblaggio digitale non sostituisce la misura di resistenza e giochi.

## Portale a due montanti

Il portale nervato usa i moduli a parete sottile già modellati, due nodi angolari e due piedi. A H 567,5 mm la distinta stima 56 componenti per 5,53 kg di plastica. L'ingombro del solo telaio è 768 × 102 × 684,5 mm. Nel profilo esportato i vassoi avanzano di 130 mm rispetto al profilo a quattro montanti. La verifica sui solidi STEP reimportati ha trovato zero intersezioni positive fra le sei piastre e il telaio con questo posizionamento. Mantengono lo stesso reticolo di 15 sedi per lato. Il portale si può applicare nel simulatore o esportare dal preset Qt e dal selettore di architettura web. Il reticolo è un secondo profilo di confronto applicabile dal medesimo configuratore e include quattro controventi esterni.

[Rapporto degli esportati del portale](../../hardware/overhead/full_3d_printed/variants/portale/reports/cad_verification.json) · [Analisi strutturale e stabilità al ribaltamento](OVERHEAD_STRUCTURAL_ANALYSIS.md)

## Reticolare a quattro controventi

Il profilo reticolare aggiunge un controvento modulare esterno per ciascuna faccia. Otto attacchi sono integrati nei moduli bassi e alti dei montanti. Il simulatore legge gli stessi parametri del CAD e verifica i controventi e i perni con volumi conservativi. Sono stati reimportati 85 solidi senza interferenze volumetriche, e sono stati verificati 50 tipi di parti in STEP, STL e 3MF.

La camera virtuale del preset è a (250, −250, 667,5) mm. Partendo dalla posizione precedente, il controvento anteriore copriva h1. La nuova posizione rende visibili i centri delle quattro caselle d'angolo con il braccio parcheggiato in tutti i 27 scostamenti di ±5 mm campionati. Il controllo riguarda linee di vista. Campo visivo della webcam, fissaggio e riconoscimento durante il moto richiedono le caratteristiche del modello reale. [Posizioni camera verificate](../../hardware/overhead/full_3d_printed/variants/reticolare/reports/camera_placement.json) · [Assieme e interferenze](../../hardware/overhead/full_3d_printed/variants/reticolare/reports/lattice_assembly_verification.json)


## Configurazione in Desktop e web locale

In **Hardware → Overhead — Struttura 100% stampata in 3D**, aprire **Telaio**, **Posizioni** o **Stampa**. I campi del telaio gestiscono altezza, ingombri, profili, lunghezza dei moduli e tipo di giunzione. Nelle posizioni si regolano gli scostamenti del robot dal centro della scacchiera, le tre coordinate della webcam e la posizione dei depositi. I campi di stampa selezionano stampante, materiale, ugello e margine sul piatto.

Un valore inserito nei campi sovrascrive il corrispondente valore del **Profilo JSON** per l'operazione selezionata. Un campo vuoto usa il valore indicato nel profilo. I numeri accettano la virgola decimale. Le impostazioni avanzate, fra cui il secondo rialzo dei vassoi e il volume di stampa effettivo, restano nel JSON. Il backend valida l'intera configurazione prima di applicarla o usarla per l'analisi. Sul web locale un profilo usato solo per lo studio resta nel modulo quando si preme **Aggiorna stato**. **Applica al simulatore** aggiorna il profilo attivo.


Il campo **Imbardata del robot (°)** in **Posizioni** imposta l'orientamento noto del robot rispetto agli assi del profilo. Il valore viene salvato con la struttura Overhead ed entra nella cinematica inversa e nella verifica degli ingombri del braccio. Le coordinate e la geometria di telaio, tavola e depositi restano nel loro riferimento. I profili senza imbardata specificata conservano il valore preesistente o assumono zero quando il dato è assente. Il campo serve alla simulazione di una misura nota. La misura sul banco e l'idoneità del montaggio richiedono le verifiche sperimentali descritte nel rapporto di sicurezza.

La scheda **Base virtuale**, disponibile in Qt e nel web locale, permette di inserire inclinazione della base, direzione del suo asse da +X verso +Y, correzione verticale e rialzo sperimentale di presa. **Applica al simulatore** salva questi valori nel profilo Overhead sotto `mount_correction`. I campi vuoti usano i valori del profilo JSON caricato. Un preset di telaio riparte da correzioni a zero. Il rialzo è validato rispetto alla tolleranza cartesiana e all'altezza utile dei pezzi. [Metodo e prove](OVERHEAD_HEIGHT_OPTIMIZATION.md#compensazione-sperimentale-della-quota-di-presa)

La vista 3D e la telecamera virtuale con il braccio visibile usano la stessa trasformazione rigida per base, corpo del robot e pinza. Nella vista 3D il pezzo trattenuto segue l'asse del polso e conserva la quota di presa relativa al pezzo. Le coordinate di scacchiera, telaio, depositi e telecamera conservano il riferimento del banco. Le sei piastre stampate sono visualizzate alle quote ricavate dal CAD. Nel candidato a due quote, le superfici superiori sono a 77 e 87 mm, mentre i fondi delle sedi rimangono a 75 e 85 mm. I test confrontano i vertici della mesh con la trasformazione cinematica e verificano l'immagine virtuale.
