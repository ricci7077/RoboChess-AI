# RoboChess Overhead stampato — Stato del candidato sperimentale

## Configurazione e quote

Il candidato per le prove virtuali di gioco è il **nervato a quattro montanti con vassoi a due quote**. Le piastre interne e intermedie sono a 75 mm e quelle esterne a 85 mm. Il nervato semplice rimane il riferimento alleggerito e occupa lo stesso spazio per il solo telaio. La piastra e le dime CAD rappresentano la geometria di riferimento per le verifiche sperimentali al banco. La staffa portante definitiva, il ritegno e il robot reale richiedono dati ulteriori. [Progetto parametrico](OVERHEAD_FULL_3D_PRINTED_DESIGN.md) · [Verifiche di sicurezza](OVERHEAD_SAFETY_REPORT.md)

| Parametro | Nervato semplice | Nervato con vassoi a due quote |
|---|---:|---:|
| Altezza del piano virtuale di montaggio dal piano di gioco | 567,5 mm | 567,5 mm |
| Ingombro esterno del telaio L × P × H | 768 × 728 × 684,5 mm | 768 × 728 × 684,5 mm |
| Moduli strutturali | 25 | 25 |
| Manicotti interni | 14 | 14 |
| Nodi | 6 | 6 |
| Chiavette | 46 | 46 |
| Totale componenti della distinta | 116 | 128 |
| Massa CAD nello scenario ASA | 15,02 kg | 15,41 kg |
| Riduzione rispetto ai 16,92 kg del riferimento | 11,2% | 8,9% |

I totali escludono nove provini e dime separati per variante. Per i vassoi a due quote, i dodici componenti aggiuntivi sono i piedistalli. I numeri delle giunzioni distinguono i manicotti intermedi, i nodi angolari e le rispettive chiavette di serraggio. Il CAD comprende anche riferimento, portale, reticolare, telaio con fermi e vassoi rialzati a quota unica. [Produzione del nervato semplice](../../hardware/overhead/full_3d_printed/variants/nervato/reports/production.json) · [Produzione del candidato a due quote](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/reports/production.json)

## Stampa e stime

| Macchina candidata | Parti assegnate | Piatti per variante | Materiale dello scenario |
|---|---|---:|---|
| Voron 350 | Montanti, traverse principali, nodi, manicotti e chiavette | 8 | ASA |
| Creality K2 | Moduli delle traverse laterali | 2 | ASA |
| Flashforge AD5X | Moduli dei vassoi | 2 | PETG |
| Bambu Lab A1 Mini | Guide, centratori e riferimenti piccoli | 1 | PETG |

La distinta identifica stampante, materiale candidato, orientamento, quantità e dimensioni per ogni componente. Lo scenario assegna ASA alle parti strutturali da studiare per il compromesso tra rigidezza e resistenza alla temperatura e PETG agli accessori indicati nella distinta. Le proprietà stampate e l'idoneità delle giunzioni dipendono da filamento, orientamento e processo. [Distinta del candidato](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/bill_of_materials/parts.csv) · [Confronto dei materiali](OVERHEAD_MATERIAL_COMPARISON.md) · [Volumi di stampa](OVERHEAD_PRINTER_COMPATIBILITY.md)

| Scenario | Nervato semplice | Vassoi a due quote |
|---|---:|---:|
| Filamento da massa CAD con extra ipotetico del 12% | 16,82 kg | 17,26 kg |
| Costo del materiale a 25 €/kg in quello scenario | 420,51 € | 431,50 € |
| Tempo macchina secondo il modello volumetrico | 602,2 h | 619,3 h |
| Filamento secondo il slicing nominale | 7,15 kg | 7,44 kg |
| Tempo macchina secondo il slicing nominale | 277,91 h | 290,28 h |

Le 13 disposizioni per variante raggiungono il minimo geometrico per le assegnazioni di stampante, materiale e orientamento fissate. I 26 piatti sono stati importati in OrcaSlicer preservando ingombri, copie e coordinate. Il calcolo nominale conclude 22 piatti con i preset originali e quattro K2 con una correzione solo diagnostica. Sei piatti A1 Mini e AD5X emettono un avviso sulla temperatura del piano. In Creality Print l'apertura diretta del 3MF nella CLI si ferma sull'associazione fra filamento e ugello. Il calcolo dei quattro layout riesce con gli STL raggruppati già inclusi nel fascicolo. I preset nominali usano pareti, infill e supporti di prova. Restano da determinare quantità, durata e costo del processo strutturale effettivo. [Distinta e scenari](OVERHEAD_BILL_OF_MATERIALS.md) · [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md)

## Verifiche cinematiche e strutturali

- La scansione delle quote e i raffinamenti hanno individuato **567,5 mm** come quota del candidato, con geometrie e configurazioni di transito documentate. Nel profilo a due quote predefinito passano 384/384 prese statiche e 320/384 trasferimenti verso l'angolo opposto. Con presa sintetica del re a 58 mm e transito a 250 mm, passano **384/384 prese e 384/384 trasferimenti**, su tutte le 64 caselle con la destinazione definita dalla matrice.
- Dalla posa di parcheggio completano **108/108 trasferimenti** per 18 coppie selezionate verso b2 e g7. I 30 depositi sono accessibili nei casi campionati fra d4 e ciascuna sede nei due sensi, per cinque tipi di pezzo e tre occupazioni sintetiche, con **900/900 direzioni** complessive e revisioni tracciate. Dieci prefissi giocati dallo stesso commit completano **86 semimosse e 106 trasferimenti** senza arresti.
- Con la base ricalibrata di ±5 mm passano **96/96 trasferimenti** nei casi campionati. Con i giunti nominali riprodotti a base spostata gli stessi 5 mm producono un errore fuori soglia in tutti i 96 rigioghi di questo gruppo. Gli altri 312 casi campionati rientrano nella soglia numerica di 2 mm. La campagna successiva recupera tutti i 72 casi falliti con imbardata usando la trasformazione nota, 64 nei depositi pieni e 8 sulla scacchiera. [Campagne e limiti](OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Registro delle prove](OVERHEAD_TEST_REPORT.md)
- Il confronto FEM con i manicotti alle sedi CAD indica una freccia minore del telaio nervato in tutti gli scenari a pari rigidezza ipotizzata. Sul candidato, la freccia al centro passa da 0,0651 mm con rotazioni continue a 0,3005 mm nello scenario più cedevole. Il primo modo passa da 29,47 a 11,94 Hz. Lo stesso scenario arriva a 0,3208 mm agli estremi orizzontali provati. Questi risultati guidano la caratterizzazione di giunti e staffa. [Dettagli strutturali](OVERHEAD_STRUCTURAL_ANALYSIS.md)
- Con quota e inclinazione ignote, 560 rigioghi hanno controllato 769.008 pose. Con inclinazione di 0,10° ed errore verticale di ±0,5 mm, tutti i contatti dei 256 casi restano entro 2 mm. In 147 casi il percorso presenta comunque un'interferenza campionata. Con trasformazione nota, il primo pilota con rialzo di 0,5 mm recupera 16/16 casi di sola quota e 8/16 casi inclinati. La verifica estesa della revisione angolare successiva prosegue. [Campagne cinematiche](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Il FEM può usare rigidezze distinte a flessione e torsione derivate da un CSV momento–rotazione. Il flusso è verificato su dati sintetici e attende misure da banco. Il configuratore mostra il picco di flessione nominale in servizio e include nel JSON le azioni terminali calcolate. [Dati e metodo](OVERHEAD_STRUCTURAL_ANALYSIS.md#importare-le-misure-dei-provini) · [Riepilogo FEM](OVERHEAD_STRUCTURAL_ANALYSIS.md#risultati-nel-configuratore)
- Nel confronto a giunti rigidi, usando le masse dei solidi posizionati nello STEP del nervato, la freccia di servizio è 0,0917 mm e il primo modo è 22,60 Hz. Con la massa delle sole aste ideali lo stesso studio restituisce 0,0651 mm e 29,47 Hz. Restano da misurare frequenze e smorzamento del telaio stampato. [Peso proprio e frequenze](OVERHEAD_STRUCTURAL_ANALYSIS.md#peso-proprio-dai-solidi-step)
- Con masse STEP e manicotti alla stessa rigidezza ipotetica di riferimento, la freccia verticale nei modelli del nervato e del reticolare è circa 0,156 mm. Il portale ha freccia verticale inferiore e si sposta lateralmente circa nove volte più del nervato lungo Y. [Confronto fra topologie](OVERHEAD_STRUCTURAL_ANALYSIS.md#massa-step-e-manicotti-cedevoli)

## File, programma e verifica di rilascio

- [Parametri CadQuery](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/source/parameters.json), [STEP](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/step), [STL](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/stl) e [3MF](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/cad/3mf) si trovano nella variante a due quote. [Assiemi e vista esplosa](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/assembly) · [Piatti 3MF](../../hardware/overhead/full_3d_printed/variants/vassoi_due_quote/slicer_profiles/geometric_plates)
- In **Hardware → Overhead — Struttura 100% stampata in 3D**, usare i campi **Telaio**, **Posizioni**, **Base virtuale** e **Stampa** in Qt o nel web locale. I due configuratori condividono validazione, simulazione ed esportazione. **Base virtuale** raccoglie inclinazione, direzione dell'asse, correzione verticale e rialzo di presa. **Analizza struttura** espone il FEM e la sensibilità dei manicotti. **Applica al simulatore** aggiorna il profilo attivo. Desktop, ChessQ Lite V6 e la visione conservano i propri profili. [Guida del configuratore](OVERHEAD_FULL_3D_PRINTED_DESIGN.md)
- La suite Windows sulla prima revisione con compensazione della quota di presa passa **347 test**. La revisione successiva della finestra angolare passa le verifiche mirate di cinematica e di configurazione Qt e web locale. Il fascicolo contiene un manifesto SHA-256. [Test](OVERHEAD_TEST_REPORT.md) · [Verifica dei requisiti](OVERHEAD_COMPLETION_AUDIT.md)

## Misure e verifiche fisiche aperte

Il montaggio sospeso richiede conferma del produttore per l'uso invertito e verifiche indipendenti di staffa, fissaggi e ritegno. Servono diametri, filetti, profondità e funzione dei fissaggi, ingombri dei connettori, massa e baricentro del braccio, carichi dinamici e in arresto, rigidezza dei manicotti e degli ancoraggi, fatica, creep, dati di presa dei pezzi reali e misure della webcam effettiva. Le prove previste partono da dime e provini al banco e proseguono con carichi sostitutivi in ambiente controllato. Il progetto rimane sperimentale. [Piano e vincoli di sicurezza](OVERHEAD_SAFETY_REPORT.md)
