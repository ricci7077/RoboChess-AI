# Apprendimento manuale del robot · Teach & Playback

Avvia RoboChess con `Avvia RoboChess.cmd` e scegli il banco in **Hardware**. Apri **Apprendimento manuale del robot — Teach & Playback** per vedere il braccio didattico in 3D. In **Vista web locale**, segui il collegamento omonimo per usare la stessa sessione da 127.0.0.1. Ogni azione effettuata in una vista è disponibile nell'altra.

## Registrare e riutilizzare una posa

1. Seleziona una casella, un deposito, **Home** o **Parcheggio**. Su un banco nominale ci sono 96 riferimenti. I depositi C0–C14 sono assegnati ai bianchi e C15–C29 ai neri nel pannello didattico. Home e Parcheggio possono partire dallo stesso punto nominale e hanno registrazioni indipendenti.
2. Scegli **Avvicinamento**, **Presa**, **Sollevamento** o **Rilascio** e il tipo di pezzo. Usa **Generico** per una posa senza associazione a un tipo di pezzo. Home e Parcheggio usano una sola posa di riferimento.
3. Usa gli incrementi cartesiani o articolari per posizionare il braccio. J4 inclina la pinza, J5 la ruota e J6 ne modifica l'apertura. **Sopra il riferimento** raggiunge la quota di sicurezza e **Quota di presa** scende alla quota del pezzo selezionato. Entrambi i comandi fanno salire il braccio prima di uno spostamento laterale quando serve. Il pannello mostra TCP, sei angoli, assi dell'utensile e delle ganasce e apertura.
4. Seleziona **Registra**. Il segno ✓ indica che esiste almeno una posa per la postazione. Il dettaglio indica se la combinazione selezionata è presente. **Richiama posa** consente di ripartire da una posa registrata per correggerla con **Aggiorna**. Usa **Elimina** per rimuoverla.
5. Seleziona **Anteprima** per verificare e visualizzare il tragitto a braccio fermo. Aggiungi più pose alla sequenza nell'ordine desiderato oppure usa la sola posa selezionata. **Riproduci** esegue il percorso verificato nel banco didattico. **Arresta** interrompe il movimento. Per proseguire si verifica un nuovo percorso dalla posa corrente. L'anteprima web mostra le proiezioni XY e XZ.

## Salvare il profilo

**Salva** e **Carica** usano un file JSON locale per configurazione nella cartella `.local/teach/` dell'applicazione. **Esporta** crea una copia trasportabile. In Qt, **Importa** apre il file. Nel web locale, incolla il contenuto del JSON esportato nel campo di importazione.

Per acquisire tramite il protocollo emulato, collega **Emulatore locale** in **Connessione e diagnostica robot**, poi usa **Registra da emulatore** o **Aggiorna da emulatore** nel pannello Teach. La lettura avviene al momento dell'acquisizione e viene salvata come posa virtuale. [Guida alla diagnostica](ROBOT_DIAGNOSTICS.md)

Il profilo contiene l'origine `virtual`, l'identificatore del banco, l'impronta della geometria e le pose con gli angoli in radianti e le coordinate in millimetri. Desktop, Full 3D Printed e Hybrid usano archivi distinti. Si può leggere anche l'alias storico `OVERHEAD_PRINTED` per il profilo con identificatore `OVERHEAD`. Se cambia la geometria, ad esempio dopo aver spostato la scacchiera, il profilo precedente torna utilizzabile ripristinando la geometria corrispondente. Una nuova registrazione si salva nella configurazione attiva.

## Verifica virtuale

La scena didattica contiene tavola, depositi e geometria del banco. È vuota per consentire di insegnare le posizioni indipendentemente da una partita. Il tipo di pezzo identifica la posa e determina la quota nominale di presa. L'anteprima e la riproduzione verificano limiti articolari e ingombri lungo l'interpolazione usando i controlli del simulatore. Una transizione articolare diretta può essere respinta fra due pose valide. In quel caso si possono insegnare e aggiungere pose intermedie, ad esempio una posa di sollevamento.

Le pose virtuali non costituiscono misure del robot fisico. Il componente che muove il simulatore è separato dal profilo e dagli input Qt e HTTP.
