# RoboChess AI Overhead Hybrid · Fase 1 · P01

**Progetto meccanico preliminare per revisione. Il via libera a fabbricazione, montaggio sospeso e prove con il robot è subordinato alle verifiche aperte.**

Il telaio P01 è disponibile nella simulazione della Fase 2. La [guida all'integrazione](INTEGRAZIONE.md) descrive il selettore Hybrid, le quote modificabili, i riferimenti CAD e gli esiti delle prove mirate.

La soluzione selezionata usa quattro montanti 4040, quattro elementi portanti 4080 montati con 80 mm in verticale, traversi terminali 4040 e tre controventi in acciaio a X. Il telaio è vincolato a un banco rigido in quattro punti d'appoggio con **due fissaggi per piede**. Il lato frontale rimane aperto verso la scacchiera. Gli accessori stampati sostengono pezzi e, come provini al banco, la webcam.

**Limite noto (BUG-001).** Nella campagna virtuale HYBRID-002 sette trasferimenti su otto sono verificati e uno ha esaurito il tempo. Il caso resta aperto nel [registro di progetto](../../../docs/registro/README.md).

| Riferimento | Quota nominale |
|---|---:|
| Faccia di montaggio del robot sul piano di gioco | **567,5 mm** |
| Origine cinematica storica nel sistema tavola | **(250; 250; 566,5) mm** |
| Altezza dal piano del banco al sommo dei profilati | **718 mm** |
| Altezza dal piano di gioco al sommo | 700 mm |
| Larghezza × profondità ai profilati | **760 × 720 mm** |
| Ingombro dei solidi metallici CAD con squadre e diagonali, senza braccio webcam | **840 × 733 mm** |
| Ingombro dei solidi metallici CAD con braccio webcam | **840 × 918 mm** |
| Interasse dei montanti | 720 × 680 mm |
| Fascia geometrica di regolazione della piastra | 552,5–582,5 mm in incrementi di 5 mm |

La geometria assume il banco a `Z = −18 mm`, coerente con lo spessore di tavola del profilo sintetico. Le viti esterne, i cavi, il corpo webcam e il ritegno esterno richiedono spazio aggiuntivo. Misurare il banco e la tavola prima di congelare lunghezze e quote. Con una tavola misurata `t` e sommo richiesto invariato a 700 mm dal gioco, il montante teorico diventa `700 + t` mm se l'appoggio resta sul banco.

## Elaborati

| File | Contenuto |
|---|---|
| [Parametri](parametri.json), [generatore CadQuery](genera_cad.py), [generatore delle viste](viste.py) | Sorgente parametrico con riuso del profilo e dei solidi dei depositi della baseline |
| [Assieme STEP](step/PRELIMINARE_assieme_hybrid.step) | 74 solidi nominati. Profilati e squadre rappresentati per ingombro, bulloneria e ritegno esterno trattati nella distinta e nel rapporto |
| [Struttura quotata](disegni/PRELIMINARE_struttura_quotata.svg) e [vista esplosa](disegni/PRELIMINARE_vista_esplosa.svg) | Tavole SVG da aprire nel browser o in un visualizzatore vettoriale |
| [Piastra quotata](disegni/PRELIMINARE_piastra_quotata.svg), [STEP piastra](step/PRELIMINARE_piastra_grezza.step), [DXF piastra](disegni/PRELIMINARE_piastra_solo_interfaccia_telaio.dxf) | Grezzo S235JR candidato da 200 × 190 × 8 mm. DXF in mm 1:1 con contorno e quattro fori lato telaio |
| [Distinta e lista d'acquisto](DISTINTA_E_ACQUISTI.md) | Lunghezze, quantità, lavorazioni, link, prezzi disponibili e voci da quotare |
| [Accessori STL](stl) e [piano di stampa](ACCESSORI.md) | Riutilizzo dei depositi e dei provini webcam |
| [Rapporto preliminare](VERIFICHE_MECCANICHE.md) e [risultato dei controlli CAD](verifiche_geometriche.json) | Esito geometrico, stima analitica e passaggi richiesti per la validazione |

Dalla radice del progetto, rigenerare con `.\.venv\Scripts\python.exe -B hardware/overhead/hybrid/genera_cad.py`. Il generatore usa CadQuery ed ezdxf. L'assieme usa l'origine della tavola. Il DXF e lo STEP della sola piastra usano il centro del grezzo come origine XY. Gli STL sono copie dei file della baseline, con la stessa geometria e gli stessi nomi.

## Riferimenti riutilizzati

Tavola 500 × 500 mm, area di gioco 440 × 440 mm, caselle 55 mm e centro di `a1 = (57,5; 57,5; 0)` mm. Il re è alto 95 mm e ha base Ø30 mm. L'inventario rimane di 32 pezzi originali. Il parcheggio di riferimento è `(250; 100; 250)` mm. Il profilo sintetico mantiene la presa del re a 58 mm e la quota di transito a 250 mm.

| Sedi | X | Y delle cinque sedi | Z del fondo | Z superficie piastra |
|---|---:|---|---:|---:|
| C0–C4 | −20 | 172, 211, 250, 289, 328 | 75 | 77 |
| C5–C9 | −59 | 172, 211, 250, 289, 328 | 75 | 77 |
| C10–C14 | −98 | 172, 211, 250, 289, 328 | 85 | 87 |
| C15–C19 | 520 | 172, 211, 250, 289, 328 | 75 | 77 |
| C20–C24 | 559 | 172, 211, 250, 289, 328 | 75 | 77 |
| C25–C29 | 598 | 172, 211, 250, 289, 328 | 85 | 87 |

Lo studio precedente del telaio stampato riporta 384/384 prese e 384/384 trasferimenti sulla matrice affollata nel profilo 58/250, 108/108 trasferimenti dal parcheggio, 900/900 direzioni campionate e 194/196 recuperi conservati nella campagna composta. Sono evidenze della scena storica e dei relativi ostacoli. Per il telaio P01 si è verificata la sovrapposizione statica di tavola e depositi. I risultati storici e le calibrazioni restano nei percorsi esistenti. [Profilo sorgente](../full_3d_printed/variants/vassoi_due_quote/reports/synthetic_motion_profile_58_250.json) · [Rapporto cinematico](../../../docs/overhead/OVERHEAD_HEIGHT_OPTIMIZATION.md) · [Handover](../../../docs/progetto/PROJECT_HANDOVER.md)
