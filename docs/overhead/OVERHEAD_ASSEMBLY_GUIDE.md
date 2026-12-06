# Montaggio digitale e campioni Overhead

Aprire lo STEP dell'assieme e la vista esplosa. Il telaio include quattro gambe, traversa centrale, traverse perimetrali e laterali, manicotti e sei nodi. Verificare che le facce delle travi arrivino a battuta e che i fori dei provini si sovrappongano. L'assieme STEP mostra corpi portanti e manicotti nella loro posizione. Chiavette e accessori sono file separati. I piani e le giunzioni reali devono essere collaudati su un banco con campioni a basso rischio; la regolazione della quota è una rigenerazione senza carico.

I provini di accoppiamento servono a identificare gioco, sbavature, usura e sfilamento. Le due dime permettono di verificare contorno e geometria dei fori contro il dispositivo appoggiato. La mensola webcam originale è una dima. Nel candidato nervato è affiancata dal provino indicizzato descritto sotto. [Vista esplosa](../../hardware/overhead/full_3d_printed/assembly/vista_esplosa.svg) · [Disegno quotato](../../hardware/overhead/full_3d_printed/drawings/schema_quotato.svg)

## Lettura dell'assieme nervato con vassoi a due quote

La tavola mostra i moduli dei montanti in blu scuro, le traverse in blu chiaro e i nodi in ocra. È uno schema di riferimento per confrontare i file digitali. Il montaggio sospeso richiede ancora le verifiche di sicurezza.

![Vista esplosa del telaio sperimentale, con montanti, traverse e nodi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/assembly/vista_esplosa.svg)

| Gruppo | Identificazione nella distinta | Controllo nel CAD |
|---|---|---|
| Quattro montanti e quattro piedi | 8 moduli `montante-1` da 200 mm, 4 moduli `montante-2` da 185,5 mm e 4 `piedino` | Ogni montante ha due moduli standard e un modulo superiore. Il piede chiude l'estremità inferiore |
| Traverse e nodi | 4 `traversa_laterale-3`, 6 `traversa_periferica-4`, 3 `traversa_centrale-5` e 6 solidi della serie `nodo` | La traversa centrale attraversa la mezzeria sopra la scacchiera. Usare lo STEP per distinguere i sei nodi e seguire le direzioni di accoppiamento |
| Collegamenti | 14 `manicotto_stampa` e 46 `chiavetta_prototipo` | Confrontare le sedi intermedie e le battute con lo STEP. Le chiavette di questa variante sono nella distinta e nei file singoli |
| Accessori e depositi | 6 piastre da 5 sedi, 12 piedistalli, 8 guide cavo, 4 centratori e 3 riferimenti | L'assieme STEP dei vassoi contiene 18 solidi e il controllo CAD registra zero intersezioni di volume positivo |

Il prospetto distingue la quota **H = 567,5 mm** sopra il piano di gioco dall'involucro esterno del telaio, **768 × 728 × 684,5 mm**. Nella variante a due quote, le quattro piastre interne e intermedie hanno il fondo delle sedi a 75 mm e le due piastre esterne a 85 mm. La faccia superiore delle piastre si trova rispettivamente a 77 e 87 mm nello STEP. La distinta conta 128 componenti della configurazione e identifica a parte i nove provini e dime. [STEP telaio](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/assembly/SPERIMENTALE_telaio_virtuale.step) · [STEP vassoi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/assembly/SPERIMENTALE_vassoi_posizionati.step) · [Controllo vassoi](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/positioned_tray_step_verification.json) · [Distinta](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/bill_of_materials/parts.csv)

![Pianta e prospetto del candidato Overhead con altezza di montaggio e involucro esterno](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/drawings/schema_quotato.svg)


## Altezza modulare e giunzioni

Nel candidato nervato la regolazione a progetto sostituisce il segmento superiore di ogni montante dopo aver scaricato completamente il telaio. I due segmenti da 200 mm rimangono gli stessi nell'intervallo in cui il segmento intercambiabile è compreso fra 100 mm e il massimo configurato. Il disegno indica H sopra il piano di gioco. Le quote di montaggio vanno ricavate dal datum misurato, dallo spessore della tavola e dai piedi.

Una coda di rondine prova l'allineamento laterale e richiede un arresto di sfilamento. Una filettatura stampata è sensibile a gioco, coppia e creep. Il manicotto sovrapposto offre un percorso geometrico supportato lungo il tubo. La chiavetta semplice viene confrontata con la chiavetta forata e il fermo trasversale. L'assieme di laboratorio contiene due tubi, manicotto, due chiavette e due fermi e ha superato il controllo digitale di intersezione positiva. Le quattro famiglie sono alternative di prova e hanno bisogno di regole misurate per scelta, carico e durata. [Provino di giunzione](../../hardware/overhead/full_3d_printed/variants/nervato/test_samples/giunzione/assembly_check.json)

## Provino regolabile per webcam

Il provino separato comprende basetta, culla, perno e indice stampati. Si verificano prima i due fori coassiali con il perno e poi i tre angoli indicizzati −20°, 0° e +20°. La piattaforma misura 34 × 32 mm e ha un foro pilota Ø4 mm. Il CAD non ha rilevato interferenze positive nei tre assiemi. La piattaforma va adattata all'interfaccia effettiva della webcam. I perni da banco e il foro pilota non sono sistemi di ritenuta qualificati. [Quote ed esito dei controlli](../../hardware/overhead/full_3d_printed/variants/nervato/test_samples/webcam/assembly_check.json)

## Giunzione con chiavetta forata nell'assieme

Il parametro `joint` seleziona **Chiavetta** o **Chiavetta con fermo**. Nel secondo caso il CAD posiziona la coppia di elementi su ogni foro di manicotti, nodi e piedi. Per il telaio nervato a quattro montanti ci sono 50 sedi, di cui 28 sui manicotti, 18 sui nodi e quattro sui piedi. Il solido STEP d'assieme contiene le chiavette e i fermi. Gli STL e i 3MF sono singoli, orientati per il piatto.

Il foro della chiavetta e il fermo hanno un gioco nominale di 0,20 mm per lato. Nella prova virtuale, spostare assialmente la chiavetta di 2 mm con il fermo in sede causa un'interferenza di 84,6 mm³. Il fermo ostacola l'estrazione lungo quell'asse. Spostando il fermo lungo il proprio asse si verifica invece un percorso libero. I test fisici dovranno quindi misurare anche lo sfilamento del fermo, il gioco dopo cicli e la resistenza del foro nelle direzioni di carico previste. La coppia serve al bloccaggio della singola giunzione. La ritenuta indipendente del robot resta da progettare e qualificare.

[Parametri dell'assieme con fermi](../../hardware/overhead/full_3d_printed/variants/nervato_con_fermi/cad/source/parameters.json) · [Verifica di estrazione](../../hardware/overhead/full_3d_printed/variants/nervato_con_fermi/reports/joint_extraction.json) · [Controllo degli assiemi](../../hardware/overhead/full_3d_printed/variants/nervato_con_fermi/reports/assembled_joint_verification.json)

## Controventi esterni del reticolare

I controventi corrono all'esterno delle quattro facce e partono dai moduli bassi per arrivare a quelli alti. I segmenti da 28 × 16 mm hanno a ogni incontro una sovrapposizione nominale di 18 mm con due metà complementari. Alle estremità le metà corrispondenti sono solidali con i montanti CAD. I fori nominali da 6,5 mm lasciano 0,25 mm per lato rispetto al perno stampato da 6 mm. Per identificare la faccia e l'ordine dei segmenti, usare il prefisso `controvento-<faccia>-<segmento>` e la vista esplosa.

Le facce 1 e 2 sono rispettivamente a Y minore e maggiore. Le facce 3 e 4 sono a X minore e maggiore. Su ogni faccia il segmento 1 comincia all'attacco basso e i numeri aumentano verso il montante opposto.

Il controllo CAD verifica allineamento, accoppiamento e ingombri. Il perno sperimentale ha una testa e il suo lato di estrazione rimane libero. Tenuta della sede, estrazione, gioco sotto cicli e resistenza della sezione dimezzata richiedono prove al banco prima di considerare un montaggio. [Vista esplosa](../../hardware/overhead/full_3d_printed/variants/reticolare/assembly/vista_esplosa.svg) · [Controllo dell'assieme](../../hardware/overhead/full_3d_printed/variants/reticolare/reports/lattice_assembly_verification.json)

## Vassoi rialzati

Il profilo con vassoi rialzati aggiunge due piedistalli cavi a ogni piastra da cinque sedi. Lo STEP dei vassoi include sei piastre e dodici piedistalli. Ogni piedistallo appoggia sotto il vassoio, con un perno in una sede cieca. Il perno da 5 mm e la sede da 5,5 mm danno 0,25 mm di gioco nominale per lato. Verificare accoppiamento, stabilità e planarità in una prova da banco del solo vassoio prima di usare l'accessorio.

Nel candidato la seduta è a 75 mm sopra il piano di gioco. La prima fila è a 20 mm dal bordo laterale e comincia a Y 172 mm. Gli ingombri dei piedistalli fanno parte del preflight. Il CAD ha verificato gli accoppiamenti alla quota scelta. [STEP dell'assieme dei vassoi](../../hardware/overhead/full_3d_printed/variants/vassoi_rialzati/assembly/SPERIMENTALE_vassoi_posizionati.step)
