# Attività Overhead stampato

- Modello virtuale comune a CAD, rendering e preflight. Implementato.
- Quote di montaggio e raggiungibilità. Report prodotto da scansione e prove complete.
- CAD stampabile di moduli, giunti e accessori. Esportati prototipi e dime.
- Materiali, anisotropia, creep, resistenza a fatica e prove con carichi sostitutivi. Aperti.
- Staffa specifica portante, ritenuta indipendente, qualifica della base invertita. Aperti.
- Depositi bidirezionali e copertura completa per tutti i pezzi. Aperto. Lo slot C0 ha superato le prove isolate dai quattro angoli.

- Conservare gli export di entrambe le generazioni, le evidenze e la distinta. Implementato.
- Verificare l'analisi strutturale anche dal configuratore web. Implementato.
- Confrontare portale e quattro montanti con i vassoi fisicamente separati dai supporti. Due campagne completate. Accesso bidirezionale complessivo ancora aperto.
- Identificare corpo webcam, interfaccia di fissaggio, orientamento e collegamenti. La dima è disponibile per il controllo geometrico.
- Integrare la chiavetta con fermo nell'assieme. Disponibile nel modello parametrico e verificata geometricamente. Restano da misurare estrazione del fermo, carichi, usura e tolleranze fisiche.
- Portare il reticolare dal confronto FEM agli esportati CAD e al simulatore. Completato in digitale. Restano le prove meccaniche dei giunti di sovrapposizione e dei perni.
- Estendere la copertura dei depositi a partire dai tratti verticali. Nel caso nervato a 567,5 mm con collegamento d4, 153 dei 180 arresti sono registrati durante una discesa, di cui 138 in corrispondenza dei depositi. Gli altri 27 sono registrati durante il trasferimento sopra il sito. Il conteggio descrive la fase di arresto. [Dati cinematici](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Integrare il rigioco nella pianificazione ordinaria. Completato su sei sedi con donna e collegamento d4, con tutte e tre le occupazioni della campagna e partenza sopra l'origine o dal parcheggio. Restano le altre 24 sedi, gli altri tipi e le sequenze composte di promozione. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Piastre esterne a 85 mm, interne e intermedie a 75 mm. Profilo, contatti statici e modello CAD verificati a due quote. Completare la verifica delle traiettorie bidirezionali e delle promozioni. [Scansione delle quote](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- A due quote, il rigioco dal parcheggio porta la donna in C12 a 6/6 da e verso d4. Estendere il confronto alle altre sedi, alle partenze da una posizione diversa dal parcheggio e agli altri pezzi. [Pianificazione](OVERHEAD_MOTION_PLANNING.md)
- Le promozioni b7b8q, g7g8q e g7f8q passano nelle posizioni verificate. Estendere le prove alle altre posizioni, agli altri colori e agli altri tipi. Ridurre il tempo del preflight composto mantenendo la verifica di collisione e la riproduzione delle identità.
- Il raccordo articolare completa e4d5 ed e5d6 tramite il comando di partita. Estendere la prova delle catture ad altre posizioni e ridurre la quantità di segmenti del raccordo verificato. [Catture e sedi provate](OVERHEAD_MOTION_PLANNING.md)
- L'arrocco e1g1 passa la simulazione sperimentale con presa sintetica a 58 mm e raccordi guidati. Integrare la ricerca nel comando di partita, ridurre i segmenti e verificare altre posizioni d'arrocco. La geometria della presa reale richiede misure. [Mosse composte](OVERHEAD_MOTION_PLANNING.md)

- Campagne dei cinque tipi completate con 900/900 direzioni fra d4 e i trenta depositi. La donna completa 48/48 direzioni da a1 e h8 nei quattro depositi estremi. Gli altri quattro tipi completano 64/64 direzioni con i depositi pieni. Restano da provare altre occupazioni per questi quattro tipi, altre coppie e ulteriori scene di partita. [Campagne](OVERHEAD_HEIGHT_OPTIMIZATION.md)
- Importare letture di flessione e torsione da CSV e applicarle al FEM. Verificato con dati sintetici. Resta l'acquisizione di misure reali. [Metodo](OVERHEAD_STRUCTURAL_ANALYSIS.md#importare-le-misure-dei-provini)
- Verificare quota e inclinazione ignote della base. Completati il calcolo statico dei contatti e 560 rigioghi con controllo di orientamento e collisione. Per gli errori composti con imbardata e traslazione orizzontale, completata la verifica geometrica di 534 contatti in 21 scenari. Completati 272 rigioghi composti sui 16 percorsi campionati. La ripianificazione composta pilota recupera 32/32 casi. Restano 164 casi da ripianificare e le verifiche al banco. La ripianificazione per inclinazione nota segue nella voce successiva. [Studio](OVERHEAD_HEIGHT_OPTIMIZATION.md#errore-di-quota-e-inclinazione-della-base)
- Correggere una trasformazione nota della base in simulazione. La base virtuale e il rialzo di presa sono configurabili in Qt e sul web. Rialzo e finestra angolare condivisa recuperano 373/373 casi campionati in precedenza. Restano da verificare altre combinazioni e la presa reale. [Esiti](OVERHEAD_HEIGHT_OPTIMIZATION.md#esito-della-campagna-estesa-di-ripianificazione)
- Preparare la validazione progressiva della struttura. Procedura e dati da registrare documentati. Restano da svolgere tutte le prove fisiche e da acquisire il riscontro del produttore sul montaggio invertito. [Sequenza](OVERHEAD_SAFETY_REPORT.md#sequenza-di-validazione-futura)
