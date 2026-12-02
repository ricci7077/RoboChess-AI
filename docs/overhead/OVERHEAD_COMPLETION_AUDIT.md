# Verifica del perimetro Overhead stampato

| Punti della specifica | Esito documentato | Evidenza o dipendenza |
|---|---|---|
| 1–5 | Baseline e ramo separati, tavola e stampanti modellate | Tag `baseline-overhead-0.4.3.dev1`, commit `b0b560a` e [compatibilità stampanti](OVERHEAD_PRINTER_COMPATIBILITY.md) |
| 6 | STEP, disegno e ROS ispezionati | Dime e impronte CAD distinte, hash degli originali nel rapporto di provenienza |
| 7 | Scansione da 250 a 600 mm ogni 25 mm, raffinamento e prove integrali ai finalisti | [Risultati cinematici](OVERHEAD_HEIGHT_OPTIMIZATION.md). Il requisito di un trasferimento qualunque su tutti i pezzi e sui vassoi resta aperto |
| 8–10 | Tre topologie confrontate in 3D, sei varianti CAD, provini per incastri e chiavette. Nell'assieme con fermi sono rappresentate 50 coppie di serraggio | [Progetto](OVERHEAD_FULL_3D_PRINTED_DESIGN.md), [trave e telaio](OVERHEAD_STRUCTURAL_ANALYSIS.md) e [giunzioni](OVERHEAD_ASSEMBLY_GUIDE.md). Resistenza, sfilamento del fermo e usura richiedono prove |
| 11 | Verifica geometrica della piastra e delle dime | Staffa portante e ritenuta indipendente aperte per funzione dei fissaggi, interfaccia e carichi ammessi |
| 12 | Montanti con moduli riutilizzabili e segmento superiore intercambiabile | Parametri CAD e prova sulle lunghezze. Regolazione fuori carico |
| 13–15 | Schede materiali, FEM lineare 2D e 3D, modi propri ideali e confronto con momenti unitari sui tre assi, distinzione delle tre compatibilità | Mancano comportamento anisotropo dei giunti, eccitazione e smorzamento reali, spettro di carico e validazione invertita |
| 16 | Vassoi, piedistalli, guide, centratori e riferimenti CAD | A due quote, 30/30 contatti statici per ciascuno dei cinque tipi depositabili. Il pedone completa 180/180 direzioni nel confronto con raccordo, la donna 179/180. Nella campagna successiva la donna completa 180/180 nei trenta depositi. Cavallo, alfiere e torre completano ciascuno 12/12 in C8 e C23. Copertura delle altre sedi, di altre scene e adattamento al corpo reale della webcam restano aperti |
| 17–19 | Sorgente parametrica ed esportati verificati in STEP, STL e 3MF. Disegno e vista esplosa | [Guida di stampa](OVERHEAD_PRINTING_GUIDE.md), distinta per parte e controlli geometrici. Manifesti e rotazioni verificati per 209 righe nelle sette distinte. Slicing effettivo e impostazioni strutturali da provare |
| 20 | Massa CAD, costo e tempo di scenario, assegnazione geometrica alle quattro stampanti | [Distinta](OVERHEAD_BILL_OF_MATERIALS.md). Tempi ed energia non misurati |
| 21–22 | Render dei solidi CAD con CadQuery, inviluppi condivisi nel preflight, comandi Qt e web sullo stesso backend | Due o quattro montanti in simulazione e CAD, con chiavetta semplice o chiavetta con fermo. Sezione e posizione dei vassoi parametriche. Il reticolo dispone di assieme CAD, simulazione e modello strutturale con le diagonali |
| 23 | Suite Windows, dieci prove integrali virtuali, scansione statica dei vassoi, rigioco inverso su sei sedi, controllo di export e accoppiamenti CAD | [Risultati](OVERHEAD_TEST_REPORT.md) e [piano di sicurezza](OVERHEAD_SAFETY_REPORT.md). Nessuna stampa o prova fisica |
| 24–28 | Rapporti separati, commit locali e archivio verificato | Sviluppo diretto nella configurazione di sessione disponibile. Desktop e Visione conservati. Montaggio sospeso non autorizzato |

Il fascicolo è utilizzabile per la simulazione e per il piano sperimentale da banco. Le misure mancanti per chiudere la staffa sono diametri e funzione dei fissaggi effettivi, filetti e profondità, posizione e ingombri dei connettori, rigidezza e durata delle giunzioni, baricentri e casi di carico del braccio in orientamento invertito. Per il supporto camera serve la geometria del modello effettivo.
