# Overhead Hybrid P01 · Verifiche meccaniche preliminari

**Elaborato per revisione. Le quote del telaio sono nominali. Il montaggio invertito del RoArm-M3-S richiede una decisione scritta del produttore e una validazione meccanica indipendente.** [Documentazione Waveshare](https://www.waveshare.com/wiki/RoArm-M3) · [Verifiche Overhead esistenti](../../../docs/overhead/OVERHEAD_SAFETY_REPORT.md)

## Confronto delle due strutture

| Criterio | A · Quattro montanti 4040 | B · Portale con due montanti 4080 rinforzati |
|---|---|---|
| Percorso dei carichi | Due traverse 4080 per la piastra, due longheroni 4080, quattro sedi a battuta e quattro appoggi vincolati. Controventi laterali e posteriore | Due appoggi concentrano le reazioni. Con montanti arretrati, servono mensole triangolate o una base che riporti il sostegno all'asse della tavola. Gli ancoraggi del portale diventano più sensibili al momento fuori piano |
| Ingombri e accesso | Riutilizza depositi 58/250 in posizione e conserva il fronte libero. Richiede un banco esteso e l'accesso laterale va verificato | Migliore accesso visivo laterale e meno montanti. La variante stampata a portale usava vassoi avanzati di 130 mm. L'assenza di interferenze nel portale storico vale per quella disposizione |
| Costo e semplicità | Tagli diritti, lunghezze ripetute e componenti a cava 8. Maggior numero di pezzi ma ridotta dipendenza da staffe speciali del portale | Due montanti in meno. La struttura di base appare più semplice prima di considerare mensole, controventi fuori piano e ancoraggio. Il vantaggio economico dipende dal banco e dalle staffe |
| Esito | **Selezionata** per riuso della geometria, percorso più simmetrico e stabilità del banco | Confronto concettuale, arrestato prima del CAD di dettaglio |

La configurazione storica stampata ha misure e cedevolezze diverse. Si riusano i datum e i criteri di verifica, mentre frecce e frequenze del candidato stampato rimangono riferimenti di quella struttura. [Variante portale già studiata](../../../docs/overhead/OVERHEAD_FULL_3D_PRINTED_DESIGN.md) · [Rapporto strutturale](../../../docs/overhead/OVERHEAD_STRUCTURAL_ANALYSIS.md)

## Assemblaggio meccanico previsto

1. I montanti poggiano su quattro punti del banco. I traversi terminali fissi lasciano libere le fasce dei depositi ai lati. Due squadre al piede di ciascun montante vincolano scorrimento e sollevamento al banco. Il tipo di banco, i fissaggi e la loro resistenza sono dati d'ingresso della revisione.
2. I due longheroni superiori poggiano su quattro sedi metalliche S01. Ciascuna prevede una battuta in acciaio, due fissaggi al longherone e due al montante. Il CAD rappresenta una sede da 40 × 56 × 60 mm, spessore candidato 8 mm. Per definire fori e boccole antischiacciamento servono la sezione reale della cava e i carichi di progetto.
3. Le traverse centrali 4080 si collegano ai longheroni con squadre metalliche e fissaggi su entrambe le cave verticali. Confermare in prova al banco posizione delle guide, appoggio, estrazione, scorrimento e coppia. Le diagonali dei tre pannelli a X lavorano a trazione, con una diagonale attiva per ciascun verso. Riservare 5 mm fra piani per superare l'incrocio senza contatto. I centri di fissaggio laterali sono a Z 70 e 650 mm e quelli posteriori a Z 15 e 595 mm. Lo sfalsamento separa le diagonali al montante comune. Le diagonali richiedono distanziali metallici alle estremità nel piano esterno, contatto pieno delle rondelle e verifica della flessione locale della vite.
4. La piastra M01 è appesa alle due traverse a `Y = 190` e `310 mm`. I quattro attacchi lato telaio sono Ø9 mm per bulloneria candidata M8 a `X = 175` e `325 mm`. Le traverse hanno faccia inferiore a `Z = 590,5 mm`. Pacchi spessore metallici con la stessa altezza ai quattro punti regolano la faccia inferiore della piastra da 552,5 a 582,5 mm. Lo spessore nominale dei quattro pacchi è 15 mm. La coppia, la lunghezza utile del filetto, la combinazione vite/dado e la ritenzione al distacco vanno verificate per ogni pacco. La regolazione si fa a banco e con la piastra scarica. Una variazione di quota richiede riscontro dei datum e della copertura geometrica prima dell'uso.
5. Il ritegno secondario usa un percorso distinto dalla piastra M01 e dalla catena primaria di fissaggio. La proposta prevede una fune d'acciaio terminata e connettori trattenuti, verso un **punto strutturale esterno** con verifica indipendente. Il lato robot richiede un punto portante diverso dall'interfaccia primaria, confermato da Waveshare o da una revisione meccanica. L'attacco, la lunghezza, il gioco, il percorso e la capacità si determinano con massa, traiettoria di caduta, arresto e spazio reale. La fornitura di sicurezza resta aperta fino a tale verifica. Definire anche quali elementi del robot potrebbero separarsi dal punto scelto e come contenerli.

Le vecchie dime da banco riportano quattro cilindri passanti Ø3,2 a `X,Y = ±17` rispetto al centro del solido di base 92 × 81,6 mm. Funzione e filettatura non sono confermate. La tavola SVG li indica come riferimento. Il DXF contiene il solo perimetro e i fori del telaio. Prima di disegnare la foratura robot servono il riscontro sul M3-S originale, la specifica del costruttore e la verifica dell'accesso alle teste, dei cavi e dell'orientamento. [Dime e riferimento STEP](../../../docs/overhead/OVERHEAD_SAFETY_REPORT.md)

## Controlli svolti

- 74 solidi validi e 74 reimportati dallo STEP. Verificati 1.026 accoppiamenti statici tra metallo, tavola e depositi e 1.431 coppie fra elementi metallici, con filtro di inviluppo e intersezione solida ove necessaria. Zero intersezioni a volume positivo nella posizione nominale. L'assieme contiene anche i riferimenti semplificati di tavola e base del robot.
- DXF riletto in mm con un contorno chiuso e quattro cerchi Ø9. STL riutilizzati dalle geometrie di riferimento. Sono esclusi da questo controllo gli ingombri della bulloneria, gli utensili di montaggio, le condizioni di regolazione diverse dalla nominale, il corpo webcam definitivo, il ritegno reale, cavi e volume spazzato dal braccio. [Esiti geometrici](verifiche_geometriche.json)
- Verifica analitica per ordine di grandezza di travi, piastra e diagonali. Nessun FEM e nessuna nuova campagna di movimento.

### Stima analitica

Il RoArm-M3-S pesa 973,5 ± 15 g secondo il produttore, senza morsetto. La piastra di acciaio da 200 × 190 × 8 mm, sottratti quattro Ø9, pesa circa 2,37 kg con densità 7.850 kg/m³. Robot e piastra da soli corrispondono a circa 32,8 N statici. Sono esclusi fissaggi, carico, cavi ed effetti dinamici. [Scheda Waveshare](https://www.waveshare.com/product/robotics/roarm-m3.htm)

| Controllo manuale | Ipotesi illustrativa | Esito nominale |
|---|---|---:|
| Freccia verticale di una traversa | 50 N interamente su una trave appoggiata da 680 mm, `E = 70.000 N/mm²`, `I = 200.000 mm⁴` ipotetico, `δ = P L³/(48 E I)` | 0,023 mm |
| Freccia verticale di un longherone | Stesso carico illustrativo e stessa sezione ipotetica con luce 640 mm | 0,020 mm |
| Flessione della piastra | Striscia efficace ipotetica larga 92 mm, spessa 8 mm, luce 120 mm e 50 N al centro. `E = 210.000 N/mm²`, appoggi semplici | 0,0022 mm, circa 1,53 MPa |
| Diagonale più inclinata | 100 N orizzontali su un pannello laterale, una sola diagonale attiva, proiezioni 680 e 580 mm, sezione netta `(30 − 9) × 3` mm² | 131 N, circa 2,09 MPa netti |
| Momento al banco | 100 N orizzontali al sommo del telaio, a 718 mm dal banco | 71,8 N·m. Coppia verticale equivalente di circa 106 N con braccio di 680 mm, prima di massa e vincoli |

Le forze di 50 e 100 N e l'inerzia 200.000 mm⁴ sono ipotesi dichiarate per confrontare gli ordini di grandezza. La somma indicativa delle prime tre frecce, circa 0,045 mm, riguarda elementi elastici idealizzati, con il caso illustrativo interamente gravante su un percorso. Contatto, rigidezza dei nodi, torsione, vibrazione, buckling e scorrimento esclusi. La capacità in arresto, fatica, sicurezza della piastra e carichi del ritegno restano aperti.

## Verifiche fisiche prima della produzione e del montaggio

| Ordine | Dati o verifica | Condizione per il passo successivo |
|---|---|---|
| 1 · Rilievo | Tavola e banco effettivi, materiale/spessore e bordo banco, planarità e livello. Massa e baricentro del M3-S, pinza, pezzi, connettori e cavi. Fotocamera, tipo di attacco e campo visivo | Disegni quotati e schede del lotto effettivo, datum condivisi con il profilo |
| 2 · Conferma produttore | Uso rovesciato, carichi assiali/radiali, funzione e profondità dei fori, punto secondario, perdita di coppia, arresto, ritenzione interna | Evidenza scritta. Se manca un punto secondario idoneo, rivedere il concept senza montaggio del robot |
| 3 · Provini e revisione del carico | Sezione cava, estrazione dei tasselli, filetto, piastra e spessori, sedi e attraverso-bulloni, bracing, base e ancoraggi. Carichi di esercizio, eccentricità, arresto, fatica, deformazioni ammissibili e tolleranze | Disegni costruttivi verificati, coppie e lunghezze definite, piano di prova approvato da chi lo esegue |
| 4 · Banco schermato | Accoppiamenti con il robot appoggiato. Poi struttura con carichi sostitutivi, vincoli registrati, misura scorrimento/rigidezza e prove dedicate per il ritegno esterno, con zona interdetta | Verbale per il telaio e per il ritegno, condizioni di arresto e criteri approvati prima della prova |
| 5 · Messa in servizio futura | Rilievo dei nuovi volumi, tolleranze, allineamento e prove controllate dei percorsi con configurazione validata | Autorizzazione separata e collaudo supervisionato |

La Fase 1 termina con il fascicolo preliminare e la lista acquisti. [Sequenza storica delle verifiche fisiche](../../../docs/overhead/OVERHEAD_SAFETY_REPORT.md)
