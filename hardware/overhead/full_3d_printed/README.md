# CAD Overhead sperimentale

File per simulazione, controllo geometrico e provini su banco. Pericoloso usare questo telaio o le dime come fissaggio sospeso prima delle verifiche richieste.

- STEP sotto `cad/step` e assieme sotto `assembly`.
- STL sotto `cad/stl`, campioni sotto `test_samples`, 3MF in `cad/3mf`.
- `cad/source/parameters.json` è il set di quote rigenerabile.
- Python parametrico in `robochess/robotics/printed_frame.py` e `robochess/robotics/printed_cad.py`.
- Dalla radice del progetto, con CadQuery 2.8, avviare `python -m scripts.printed_overhead export --config hardware/overhead/full_3d_printed/cad/source/parameters.json --out cartella`.

Consultare i rapporti in `docs/overhead`.


La cartella `variants/nervato` contiene la variante alleggerita e due provini separati, per il bloccaggio trasversale e la webcam indicizzata. I due rilasci CAD restano separati. La rigenerazione usa il repository RoboChess e l'opzione CadQuery in `.[cad]`. Nell'app il telaio si apre da Hardware dopo aver selezionato Overhead. Il menu delle quote mostra il riferimento e il candidato nervato. Il browser locale applica gli stessi parametri e usa la medesima analisi.

La variante `variants/portale` comprende il telaio nervato a due montanti, le sei piastre posizionate separatamente in STEP, i report e la distinta. Il campo `tray_y` sposta la prima fila di depositi lungo la tavola. Per confrontare il portale con i vassoi davanti ai montanti, i parametri salvati usano `tray_y=20` mm. Si tratta di una configurazione comparativa sperimentale e i limiti di appoggio sono documentati nell'analisi strutturale.

La variante `variants/nervato_con_fermi` contiene il candidato nervato con 50 chiavette forate e 50 fermi posizionati. La relativa opzione è disponibile nel configuratore Qt e nel web locale. Gli ingombri aggiuntivi dei 100 elementi sono inclusi nella simulazione. I file documentano un assemblaggio sperimentale.

La variante `variants/reticolare` aggiunge quattro controventi esterni modulari. Il preset **Reticolare sperimentale · 567,5 mm** usa i solidi nel simulatore e gli ingombri delle diagonali nel preflight. La geometria, il FEM e i rapporti sulle giunzioni sono sperimentali.

La variante `variants/vassoi_rialzati` aggiunge appoggi sotto le sei piastre a quota 75 mm rispetto al piano di gioco. È selezionabile con il preset Qt **Nervato con vassoi rialzati · 75 mm**, oppure tramite i parametri del configuratore web. L'assieme dei vassoi e la verifica dei contatti verticali hanno rapporti dedicati.

La variante `variants/vassoi_due_quote` mette la piastra più lontana dalla tavola a 85 mm su ciascun lato e le altre quattro a 75 mm. Usa otto piedistalli da 88 mm e quattro da 98 mm, misurati senza il perno superiore. È disponibile dal preset Qt **Nervato con vassoi a due quote · 75/85 mm**. Nel web locale il campo `outer_tray_z` imposta la quota esterna e `tray_z` quella delle altre piastre. Il profilo storico usa `outer_tray_z` a `null` oppure omette il campo. [Parametri della variante](variants/vassoi_due_quote/cad/source/parameters.json) · [Contatti simulati](variants/vassoi_due_quote/reports/multitype_mixed_height_contacts.json)
