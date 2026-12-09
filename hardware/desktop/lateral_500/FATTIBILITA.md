# Desktop Laterale 50 cm · fattibilità preliminare

**Il montaggio entra nella pianta proposta e i 30 depositi hanno pose statiche di presa e rilascio. Il campione di trasferimenti ha completato 0 prove su 12.** La configurazione resta sperimentale. La fattibilità per una partita sull'intera scacchiera è da dimostrare.

[Pianta dall'alto quotata](PIANTA_QUOTATA.svg) · [Dati e profilo della campagna](PROVE.json)

La [diagnosi mirata della Fase 4D](DIAGNOSI_4D.md) ha recuperato il preflight h2 → h3 dopo la correzione della posa di aggancio. I dati della Fase 4C descrivono il pianificatore precedente.

> **Aggiornamento DESKTOP-004E.** La [campagna di copertura](COPERTURA.md) sostituisce i conteggi di questa pagina. Con la presa del re a 60 mm e la quota di crociera a 158 mm, il montaggio nominale prende in verticale 32/64 caselle con tutti i tipi e 30/30 depositi. Esegue tutte le mosse raggiungibili: 856/856 trasferimenti, 103/103 casi speciali e 1483/1483 mosse di partita. La copertura completa non è raggiungibile con un montaggio laterale. I 38/64 della tabella più sotto contavano anche prese inclinate o con la base ruotata, che il pezzo agganciato non consente. Home è ora a (400, 250, 158) mm. [Procedura di collaudo](COLLAUDO.md)

## Pianta e quote

| Componente | Riferimento del candidato selezionato |
|---|---|
| Scacchiera | 500 × 500 mm esterni, area di gioco 440 × 440 mm, casella 55 mm e cornice 30 mm per lato |
| Base | Asse a 50 mm dal bordo destro e a metà lato, orientamento 180° verso la tavola. Ingombro del `base_link.stl` 98,52 × 81,60 mm in pianta. Luce minima fra base e tavola 7,48 mm |
| Piano di appoggio | Base senza rialzo rispetto al piano su cui poggia la scacchiera. Lo spessore della tavola è assunto pari a 18 mm. L'appoggio vale quindi Z = −18 mm e l'origine cinematica ROS Z = −17 mm rispetto alla superficie di gioco |
| Depositi | Due piastre da 120 × 200 mm, 3 colonne × 5 righe con passo 40 mm. Bianchi sopra la base e neri sotto. Le piastre virtuali da 9 mm poggiano sul piano comune. Per le basi nominali fino a Ø30 mm rimangono 10 mm fra pezzi adiacenti |
| Home e parcheggio nominali | TCP a (400, 250, 135) mm. In Teach & Playback e nella calibrazione, Home e Parcheggio possono essere registrati separatamente |
| Ingombro statico | 630 × 500 mm per tavola, piastre e base. Fissaggi, cavi, alimentatore e movimento del braccio richiedono spazio aggiuntivo |

Le quote del centro a1 sono (57,5, 57,5, 0) mm. L'asse della base è a (550, 250, −17) mm nel riferimento cinematico. I 32 pezzi originali sono l'intero inventario. Il re è alto 95 mm con base Ø30 mm. Gli altri pezzi e la quota di presa iniziale usano i valori del modello Desktop e si possono correggere in **Hardware**. Anche le masse si possono inserire dopo averle misurate. Ingombro, serraggio del morsetto, stabilità del banco e carico reale richiedono misure fisiche. [Modello ROS Waveshare usato nel progetto](https://github.com/waveshareteam/roarm_ws/tree/40dbd84b553695212fab713e8465f817ba95454d/src/roarm_main/roarm_description)

## Selezione del montaggio

La distanza orizzontale dal centro della casella più lontana vale circa 482,6 / 505,6 / 528,8 / 552,2 mm per arretramenti dell'asse di 0 / 25 / 50 / 75 mm rispetto al bordo. Le prime due quote sono escluse dall'impronta della base, che verso la tavola occupa 42,522 mm prima del margine di collisione. Il diametro massimo di lavoro dichiarato da Waveshare è 1.120 mm. La quota e l'orientamento dell'utensile riducono la portata utile di presa. [Specifiche Waveshare](https://www.waveshare.com/product/robotics/roarm-m3.htm)

Lo screening ha mantenuto la base centrata e orientata a 180° verso la tavola. Ha verificato nove caselle sentinella con pedone e re e sei depositi con pedone e donna. Un punto vale nel punteggio se esistono la posa sopra la sede e le pose statiche di presa e rilascio per entrambi i pezzi. Il passo dei depositi è stato fissato a 40 mm per lasciare spazio alle dita in un ingombro di tre colonne. Le combinazioni sono state ordinate per punti validi, quindi copertura statica parziale, distanza della base e rialzo.

| Asse dal bordo | Rialzo | Caselle del campione | Depositi del campione |
|---:|---:|---:|---:|
| **50 mm** | **0 mm** | **5/9** | **6/6** |
| 50 mm | 18 mm | 6/9 | 4/6 |
| 65 mm | 0 mm | 5/9 | 6/6 |
| 65 mm | 18 mm | 5/9 | 4/6 |
| 75 mm | 0 mm | 5/9 | 6/6 |
| 75 mm | 18 mm | 5/9 | 6/6 |

## Verifica nominale del montaggio selezionato

La prova in posa usa una scena senza altri pezzi, il modello ROS nell'assetto appoggiato, il controllo degli ingombri, una posa alla quota di transito di 135 mm e il limite di presa del profilo di 15° dalla verticale. Al contatto controlla la pinza aperta e la chiusura con il pezzo nel modello di collisione. In questa scena il rilascio statico ripercorre la stessa manovra delle dita. Le pose di contatto sono verificate individualmente, senza presumere che appartengano allo stesso ramo articolare.

| Verifica | Caselle | Depositi |
|---|---:|---:|
| Posa statica sopra la postazione | 64/64 | 30/30 |
| Presa statica per tutti i tipi applicabili | 38/64 | 30/30 |
| Rilascio statico per tutti i tipi applicabili | 38/64 | 30/30 |
| Contatto statico per almeno un tipo | 42/64 | 30/30 |
| Nessuna posa di contatto accettata | 22/64 | 0/30 |

Il pedone raggiunge staticamente 42 caselle e il re 38. Le caselle senza contatto accettato si concentrano nelle colonne a–c, sul lato opposto al robot. Nei depositi sono stati provati i cinque tipi catturabili.

I **12 trasferimenti sintetici** partono da Home con i pezzi circostanti indicati nei dati. Comprendono due angoli lontani, caselle vicine e centrali, pedone, re e trasferimenti da e verso i depositi di entrambi i colori. Ogni prova controlla posa, interpolazione articolare, manovra delle dita e ingombro del pezzo trasportato. Budget di 20 s e tre alternative oltre al primo percorso. **0 riusciti, 12 respinti, 0 timeout.** In nove casi il primo controllo respinge la scena subito dopo la presa con il pezzo agganciato. Nei tre rimanenti la prima ricerca si arresta in discesa, per continuità articolare e in due casi anche per collisione in posa. Una ricerca esaurita indica l'esito con quel budget e quei contorni. [Esiti per trasferimento](PROVE.json) · [Script di verifica](../../../scripts/check_lateral_500.py)

## Confronto sintetico

| Indicatore | Desktop originale | Desktop Laterale 50 cm | Overhead Hybrid P01 |
|---|---|---|---|
| Posizione e quota del robot | Asse a 18 mm dal bordo sinistro. Z dell'origine ROS −55 mm. Geometria sintetica con sovrapposizione XY dell'impronta alla tavola | Asse a 50 mm dal bordo destro. Appoggio comune, rialzo 0 mm. Z origine ROS −17 mm | Asse al centro, montaggio capovolto. Piano di montaggio a 567,5 mm dalla scacchiera |
| Ingombro XY | 384 × 565 mm | 630 × 500 mm | 840 × 918 mm con P05 |
| Statiche, stesso protocollo in scena libera | 64/64 in transito. Presa e rilascio su 60/64 caselle e 30/30 depositi per tutti i tipi applicabili | 64/64 in transito. Presa e rilascio su 38/64 caselle e 30/30 depositi per tutti i tipi applicabili | Copertura di tutte le caselle e di tutti i depositi da misurare con questo protocollo |
| Trasferimenti completi | Storico Desktop 238/246, su scenari e profili precedenti | 0/12 in questo campione | Storico P01 7/8, con 1 timeout |
| Collisioni e limiti | Storico Desktop 8 arresti di preflight su 20 scenari, con il protocollo precedente | 9 prese respinte col pezzo agganciato e 3 discese respinte. Portata limitata sul lato lontano | Limiti P01 già documentati, inclusa la visuale con il supporto webcam nominale |
| Vantaggio e limite principale | Pianta più stretta e più pose statiche sul banco originale da 310 mm | Banco da 500 mm senza telaio sospeso. I trasferimenti del campione restano bloccati | Portata più uniforme dal centro. Telaio e montaggio invertito da collaudare |
| Costo aggiuntivo indicativo | €0 di telaio, con materiali dei vassoi e fissaggio fuori stima | €0 di telaio. Circa €7 di PET-G per due piastre piene equivalenti, calcolati a 1,27 kg/L e al listino storico di 12,67 €/kg. Stampa, finitura, ancoraggio e spedizione esclusi | Subtotale storico verificabile del telaio €355,96. Con P05 e bobina €372,44. Lavorati, ritegno e spedizione esclusi |

Il confronto dei trasferimenti accosta campagne con scenari e budget differenti. Lo screening statico completo di questa fase è stato applicato al Desktop originale e al Laterale. [Prove storiche Desktop](../../../docs/desktop/DESKTOP_TEST_REPORT.md) · [Prove Hybrid già disponibili](../../overhead/hybrid/INTEGRAZIONE.md) · [Stima storica materiali](../../overhead/hybrid/DISTINTA_E_ACQUISTI.md)

## Verificare nel programma

In **Simulatore 3D**, usa **Configurazione → Desktop — Laterale 50 cm** e scegli **Dall’alto**. La scelta è condivisa con Hardware e con la vista web locale. I profili di Teach & Playback e della calibrazione guidata sono distinti per configurazione e geometria. Durante un movimento o una sessione robotica attiva, il simulatore mantiene la configurazione in uso. L'intero rapporto riguarda il simulatore.
