# Compatibilità delle stampanti

| Stampante | Volume nominale o ipotesi (mm) | Assegnazione geometrica proposta |
|---|---|---|
| Voron 350 | 350 × 350 sul piano. Z 250 come ipotesi di lavoro modificabile | Montanti, traverse principali, nodi, manicotti e chiavette |
| Creality K2 standard | 260 × 260 × 260 | Moduli delle traverse laterali. Le versioni Pro e Plus dichiarano rispettivamente 300 e 350 mm per asse |
| Flashforge AD5X | 220 × 220 × 220. Ugello standard 0,4 mm, estrusore massimo 300 °C | Moduli dei vassoi |
| Bambu Lab A1 Mini | 180 × 180 × 180, macchina aperta | Dime, provini, guide, centratori e riferimenti piccoli |

Il controllo usa l'orientamento piatto, una rotazione di 90° sul piatto quando necessaria e un margine per lato iniziale di 6 mm. Volume effettivo, margine e ugello sono configurabili. Le temperature massime nominali non provano la possibilità di stampare un materiale. Prima di assegnare un filamento verificare camera, piano, ugello, asciugatura, margini e accessori reali.

Nel configuratore **Hardware → Overhead → Stampa**, in Qt e sul web locale, i campi **Volume utile X, Y, Z**, **Limite temperatura dell’ugello**, **Camera di stampa** e **Materiali dichiarati** si riferiscono alla macchina selezionata. Inserire i materiali separati da virgola, per esempio `PETG, ASA`. Un campo vuoto conserva il valore del profilo corrente. Per ripristinare il preset della macchina, inserire `auto` nei campi di testo o selezionare **Ripristina preset** per la camera. Se si cambia macchina mantenendo lo stesso profilo, verificare gli eventuali valori personalizzati. Il volume utile e il margine alimentano il controllo geometrico. Camera, temperatura e materiali vengono riportati come dati della configurazione e non attestano un processo di stampa validato.

[Voron Design](https://docs.vorondesign.com/hardware.html) · [Creality K2 Series](https://www.creality.com/products/k2-series) · [Flashforge AD5X](https://wiki.flashforge.com/resource/pictures/ad5x_picture/ad5x_introduction/ad5x_quick_start_guide_%28cn%2Ben%29.pdf) · [Bambu Lab A1 Mini](https://store.bblcdn.eu/s8/default/87c1a9ef9f3a438a87d8f19fd8faea58/Bambu-Lab-A1-mini-tech-specs.pdf)
