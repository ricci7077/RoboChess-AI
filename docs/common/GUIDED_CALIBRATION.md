# Calibrazione guidata intelligente · Fase 4B

Avvia `Avvia RoboChess.cmd` e apri **Hardware → Calibrazione guidata intelligente**. Nel web locale segui il collegamento omonimo dalla pagina di configurazione. Qt e web condividono la stessa procedura, la scena didattica e il feedback emulato del RoArm-M3-S.

## Acquisire i riferimenti

1. Seleziona Desktop, Full 3D Printed o Hybrid. Premi **Inizia calibrazione** e conferma dimensioni della tavola e geometria indicate. La procedura collega l'emulatore.
2. Usa i riferimenti predefiniti a1, h1, a8, h8, d4 ed e5 oppure **Imposta riferimenti**. Puoi scegliere un punto per ogni quadrante 2×2 agli angoli e almeno due punti centrali fra c3 e f6.
3. Segui la casella evidenziata. **Vai alla posizione** usa l'avvicinamento controllato del simulatore. **Prepara posa statica** mette la punta nella posizione selezionata dopo verifica di cinematica, limiti e ingombri della singola posa. Questa seconda azione prepara il banco per l'acquisizione virtuale senza simulare una traiettoria.
4. Accosta la punta al centro a 35 mm sopra la superficie usando, se necessario, i passi cartesiani o articolari di Teach & Playback. Usa **Leggi feedback** per leggere XYZ e giunti. Ogni pressione di **Registra** acquisisce il feedback corrente e controlla la coerenza con la postazione selezionata. Dopo una registrazione la procedura evidenzia il prossimo riferimento mancante.
5. Seleziona **Stima piano e griglia**. I riferimenti definiscono due assi ortogonali e una scala comune sul piano XY, oltre a una quota di origine e due pendenze. La stima controlla che scala e orientamento siano compatibili con il banco e rifiuta riferimenti con residuo superiore a 2 mm. Dal piano si ottengono i centri e le quote candidate delle 64 caselle.

## Controllare caselle, depositi e riferimenti di servizio

Seleziona una casella e usa **Verifica percorso** con il braccio in una posizione diversa. La procedura predispone un avvicinamento dalla posa corrente e usa il pianificatore articolare del simulatore per verificare continuità, limiti e collisioni. La verifica riguarda quella transizione. Le altre posizioni conservano lo stato di candidate o da controllare.

Per una correzione, seleziona la casella, muovi la punta con i controlli Teach e premi **Correggi**. Una correzione individuale modifica il punto selezionato e conserva la stima complessiva della griglia. La procedura parte dalle coordinate nominali dei depositi esistenti. Puoi selezionare e acquisire o correggere ciascuno dei 30 depositi del banco nominale. Home e Parcheggio possono avere registrazioni indipendenti, anche quando condividono la stessa posa nominale. Per sostituire una posa già acquisita seleziona la conferma nel pannello.

Il pannello distingue le posizioni registrate, le posizioni calcolate e le correzioni individuali. Il segno ✓ indica una traiettoria verificata virtualmente e il segno ! indica un controllo da riesaminare. La verifica del percorso dalla posizione corrente è un passaggio distinto dalla preparazione della posa statica. Sul profilo Printed nominale, C29 è fuori portata alla quota di riferimento adottata e viene segnalato come candidato da controllare.

## Salvare, riprendere ed esportare

Usa **Salva progresso** in qualsiasi passaggio e **Riprendi da disco** per ripartire dall'ultimo salvataggio della stessa configurazione e geometria. Se la bozza aperta contiene altre pose, il ripristino richiede la conferma. **Salva profilo** crea una revisione distinta nella cartella locale `.local/calibration/`. Un cambio a tavola, depositi, cinematica o telaio usa una nuova cartella legata alla geometria. I profili precedenti sono conservati e tornano disponibili quando ripristini la geometria associata.

**Esporta JSON** include riferimenti, correzioni, coordinate di superficie e TCP, articolazioni acquisite, stato delle verifiche e rapporto. La calibrazione ha un proprio archivio e il salvataggio lascia disponibili le pose didattiche già registrate. Il pannello e l'esportazione distinguono lo scostamento geometrico dalla griglia nominale, il residuo della stima e lo scostamento di posizionamento emulato per punto. Errore di posizionamento fisico, ripetibilità, errore della pinza ed errore di calibrazione fisica sono campi da misurare sul banco reale.
