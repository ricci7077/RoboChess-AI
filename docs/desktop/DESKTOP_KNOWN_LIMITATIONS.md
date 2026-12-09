# Limiti Desktop

La copertura completa e il collaudo fisico restano aperti. La decisione d'acquisto per il robot appoggiato usa i risultati storici della scacchiera da 35 mm. Gli arresti di preflight nei replay di partita sono archiviati con le scene riproducibili. [Limitazioni originali](../guide/KNOWN_LIMITATIONS.md)

## Desktop Laterale 50 cm

- **Copertura parziale per geometria.** Con il montaggio nominale il braccio prende in verticale 32 caselle con tutti i tipi di pezzo e i 30 depositi. Le colonne a e b sono oltre la portata. La colonna c, d1, d2, d7, d8 e, per il re, d3, d6, e1 ed e8 richiederebbero una presa inclinata. Il pezzo agganciato deve invece restare verticale al contatto. La presa verticale della famiglia articolare diretta arriva a circa 338 mm dall'asse per i pezzi bassi e a 329 mm per il re. [Campagna di copertura](../../hardware/desktop/lateral_500/COPERTURA.md)
- **Mosse fuori portata.** Il programma le respinge subito, prima della pianificazione, con il messaggio «Presa fuori dalla portata del montaggio laterale» e la casella interessata. Gli arrocchi sono sempre fuori portata, perché il re in e1 ed e8 non si prende in verticale. Queste mosse si eseguono a mano o in modalità digitale.
- **Nessuna variante laterale arriva a 64 caselle.** Il miglior montaggio provato, con base e vassoi su un rialzo di 50 mm, arriva a 38/64 caselle e 30/30 depositi. Anche con caselle da 36 mm restano escluse 10 caselle delle colonne a e b. [Varianti](../../hardware/desktop/lateral_500/VARIANTI.json)
- **Ipotesi da misurare.** La quota di presa del re è 60 mm, invece dei 35 mm del Desktop originale, e la quota di crociera è 158 mm. Spessore della tavola, masse, zeri dei giunti, corrispondenza fra riferimento ROS e firmware e velocità dei servo non sono misurati.
- **Sensibilità alle quote.** Un errore di quota della tavola di −2 mm, non compensato dalla calibrazione, fa premere il pezzo di 2 mm sul vassoio al rilascio. La calibrazione delle quote al banco è quindi necessaria prima di usare i depositi.
- **Collaudo.** Nessuna funzione fisica del Laterale è valida senza il [verbale di collaudo supervisionato](../../hardware/desktop/lateral_500/COLLAUDO.md).
