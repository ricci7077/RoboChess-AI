# Desktop Laterale 50 cm · procedura di collaudo supervisionato

**Questa procedura non è stata eseguita.** Descrive come verificare al banco le funzioni che la [campagna di copertura](COPERTURA.md) ha dimostrato solo in simulazione. Nessuna funzione fisica del Laterale è valida finché il verbale in fondo non è compilato e firmato.

La campagna virtuale indica quali caselle sono raggiungibili con il montaggio attuale. Le colonne a–c e parte della colonna d restano escluse per geometria. Il collaudo riguarda soltanto le caselle e le mosse che la campagna dà come riuscite e robuste.

## Condizioni di partenza

- Autorizzazione scritta dell'utilizzatore per accesso al braccio, alimentazione e movimenti. Il robot reale resta disabilitato nel programma finché l'autorizzazione non viene data.
- Un responsabile del collaudo sempre presente, con la mano sul **sezionatore fisico** dell'alimentazione. L'arresto software sospende i comandi, ma un movimento già accettato dal firmware può completarsi.
- Zona libera: nessuna persona entro il raggio del braccio, circa 0,6 m dall'asse della base. Un supporto per sostenere braccio e carico in caso di perdita di coppia.
- Base fissata con il morsetto o la staffa scelti, serraggio annotato. Cavi fissati lontano dalle articolazioni.
- Profilo **Desktop — Laterale 50 cm** caricato. Le misure reali vanno in un profilo separato in `.local/`, non nel profilo nominale.
- Velocità ridotta per tutta la procedura, con un valore annotato a verbale. La campagna stima fino a qualche rad/s alla velocità nominale del simulatore. La velocità dei servo ST3215 va confrontata con la scheda del produttore prima di aumentarla.

## Misure da registrare prima dei movimenti

| Grandezza | Valore nel profilo | Misura |
|---|---|---|
| Asse della base dal bordo destro | 50 mm | |
| Quota del piano della base rispetto alla superficie di gioco | −18 mm | |
| Spessore della tavola | 18 mm (ipotesi) | |
| Altezza e diametro dei sei pezzi | P 40/22, C 49/26, A 55/26, T 46/26, D 64/28, R 95/30 mm | |
| Quota di presa del re | 60 mm (ipotesi DESKTOP-004E) | |
| Quota di presa degli altri pezzi | 19, 26, 27, 22, 32 mm | |
| Masse dei pezzi | non misurate | |
| Zeri dei giunti e corrispondenza fra riferimento ROS e firmware | non verificati | |
| Apertura utile della pinza a vuoto e sul pezzo | 16–40 mm nel modello | |

## Sequenza

Per ogni passo: un tentativo alla volta, braccio fermo e verificato prima del successivo. Al primo scostamento, arresto e ripristino come descritto più sotto.

1. **Senza pezzi.** Home, parcheggio e transito sopra una casella vicina (h1), una centrale (e4) e una lontana tra quelle coperte (d4). Discesa a vuoto fino alla quota di presa del pedone. Misurare l'errore XYZ del TCP rispetto al centro della casella su tre ripetizioni.
2. **Con un pezzo leggero.** Un pedone in e4, presa e deposito in e5 e ritorno. Poi lo stesso in h2 e d4. Annotare l'allineamento delle dita, lo scivolamento e l'eventuale contatto con la tavola.
3. **Con i pezzi vicini.** Pedone in e4 circondato da otto pezzi alti. Poi il re in f2 con presa a 60 mm. Verificare che il corpo della pinza non tocchi la testa del re e che le dita non spostino i vicini.
4. **Con i depositi.** Cattura simulata verso il vassoio bianco (C0) e verso quello nero (C15). Poi recupero dal deposito per una promozione in h8. Ripetere con vassoi quasi pieni.
5. **Una partita a velocità ridotta.** Solo mosse che la campagna dà come riuscite. Mosse fuori portata, arrocchi compresi, si eseguono a mano o in modalità digitale. Il programma le rifiuta con il messaggio «Presa fuori dalla portata del montaggio laterale».

## Arresto e ripristino

1. Premere l'arresto software e, se il braccio continua a muoversi, il sezionatore fisico.
2. Non toccare il braccio finché non è fermo o sostenuto.
3. Fotografare la scena e annotare fase, casella, pezzo e messaggio. Salvare la partita: con l'arresto attivo il file conserva l'inventario confermato e i dati dell'interruzione.
4. Riportare a mano pezzi e pinza nella scena confermata. Usare **Ripristina scena confermata** e verificare con la telecamera che la scena coincida.
5. Riprendere dal passo interrotto solo dopo aver capito la causa. Annotare l'evento a verbale.

## Verbale

| Campo | Valore |
|---|---|
| Data e luogo | |
| Revisione e seriale del braccio, firmware | |
| Responsabile del collaudo | |
| Autorizzazione dell'utilizzatore (riferimento) | |
| Velocità impostata | |
| Profilo misurato usato (nome del file in `.local/`) | |

| Passo | Esito (superato / non superato / non eseguito) | Errore XYZ massimo (mm) | Arresti | Note |
|---|---|---|---|---|
| 1 Senza pezzi | | | | |
| 2 Pezzo leggero | | | | |
| 3 Pezzi vicini | | | | |
| 4 Depositi | | | | |
| 5 Partita a velocità ridotta | | | | |
| Arresto e ripristino | | | | |

Firma del responsabile: ______________________ Firma dell'utilizzatore: ______________________
