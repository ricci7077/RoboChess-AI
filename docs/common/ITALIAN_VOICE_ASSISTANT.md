# Assistente vocale italiano

RoboChess AI **0.4.5.dev0** integra le voci italiane locali di Windows e i comandi vocali offline di Vosk. Gli annunci e le spiegazioni funzionano anche senza microfono e senza robot. La scheda **Allenatore** e il pulsante omonimo aprono lo stesso pannello Stockfish. [Guida all’allenatore](SMART_CHESS_ASSISTANT.md)

## Prima prova

1. Dalla cartella del progetto avvia `.\.venv\Scripts\python.exe -m robochess` e apri **Voce**.
2. Spunta **Attiva assistente vocale**, scegli una voce italiana e premi **Prova voce**. Puoi regolare volume e velocità e attivare separatamente gli annunci delle mosse, le spiegazioni e gli avvisi.
3. Avvia una partita e gioca una mossa. Gli annunci descrivono pezzo e case, catture, arrocco, promozione, scacco, matto e patta quando rilevanti. Durante una partita assistita la risposta di Stockfish viene annunciata dopo la replica fisica confermata. La vista **Visione AI** continua a mostrare l’istruzione da eseguire.
4. In **Allenatore** attiva l’analisi e chiedi un suggerimento. La voce rispetta il livello scelto. Al primo livello legge minacce, posizione critica e indizio, al secondo il pezzo da muovere, al terzo il consiglio («Ti consiglio di spostare il cavallo da gi uno a effe tre»), il giudizio a parole e i motivi. Le valutazioni sono pronunciate in pedoni («leggero vantaggio del Bianco, circa mezzo pedone»), non in centipawn. **Spiega ultima mossa** legge il giudizio e, dopo un errore, la mossa migliore e la risposta più forte dell’avversario.
5. Seleziona **Salva impostazioni vocali** per registrare le preferenze nel profilo locale. **Interrompi voce** cancella la riproduzione corrente e la coda.

### Voce neurale Piper

La voce consigliata è **Paola** di [Piper](https://github.com/OHF-Voice/piper1-gpl), una sintesi neurale che funziona offline sulla CPU e suona molto più naturale delle voci Windows. Con **Voce italiana → Automatica** RoboChess sceglie Piper quando è installata. Se la voce neurale non si avvia, la stessa frase viene ripetuta con la voce di Windows. Se scegli Piper esplicitamente, l’errore resta visibile nello stato della sintesi.

Dalla radice del progetto installa il pacchetto nel virtualenv e scarica la voce in `.local/voice/piper`. Lo script verifica dimensione e SHA-256 dei due file, circa 60 MB in tutto.

```powershell
.\.venv\Scripts\python.exe -m pip install "piper-tts==1.9.0"
.\.venv\Scripts\python.exe scripts\piper_voice.py
```

Premi **Rileva voci**: compare **Paola · voce neurale Piper, qualità media**. Volume e velocità valgono anche per Piper. Ogni frase viene sintetizzata in memoria in un processo separato e riprodotta senza file temporanei. Con la variabile `ROBOCHESS_PIPER_DIR` puoi indicare un’altra cartella di voci. Il pacchetto `piper-tts` è distribuito con licenza GPL-3.0 come Stockfish; il dataset della voce Paola è CC0. [Scheda della voce](https://huggingface.co/rhasspy/piper-voices/tree/main/it/it_IT/paola/medium)

### Voci Windows

La sintesi Windows usa **Windows Speech Synthesis (OneCore)** tramite Windows PowerShell, con le voci locali elencate in **Voce italiana**. Il controllo eseguito su Windows x64 con Python 3.13.18 ha sintetizzato in memoria con Microsoft Cosimo e Microsoft Elsa. Se l’elenco è vuoto, aggiungi il componente **Sintesi vocale** della lingua italiana dalle impostazioni di Windows e premi **Rileva voci**. L’aggiunta della lingua può richiedere un download iniziale. [Guida Microsoft alle voci](https://support.microsoft.com/en-us/accessibility/windows/narrator/appendix-a-supported-languages-and-voices)

## Configurare il riconoscimento

Il riconoscimento è facoltativo. Dalla radice del progetto installa Vosk 0.3.45 e sounddevice 0.5.6 nel virtualenv esistente.

```powershell
.\.venv\Scripts\python.exe -m pip install "vosk==0.3.45" "sounddevice==0.5.6"
```

Scarica il modello italiano **vosk-model-small-it-0.22** da circa 48 MB, con licenza Apache 2.0. Estrai la sua cartella in `.local/voice/`, in modo che esista il file `.local/voice/vosk-model-small-it-0.22/am/final.mdl`. Puoi usare la variabile `ROBOCHESS_VOSK_IT` per indicare un’altra posizione del modello. Dopo l’installazione la sintesi e il riconoscimento lavorano localmente. [Modelli Vosk](https://alphacephei.com/vosk/models) · [Vosk per Python](https://pypi.org/project/vosk/0.3.45/) · [sounddevice](https://pypi.org/project/sounddevice/0.5.6/)

## Parlare con l’assistente

Spunta **Abilita comandi vocali** e scegli il microfono predefinito o uno di quelli trovati con **Rileva microfoni**. Tieni premuto **Premi per parlare**. Quando compare **In ascolto**, pronuncia una sola frase e rilascia. L’acquisizione dura al massimo sei secondi, si interrompe anche chiudendo la scheda o l’app e resta sospesa durante la riproduzione vocale. I campioni PCM vengono elaborati in memoria.

| Frase | Azione |
|---|---|
| «Suggerimento» | Chiede un suggerimento al livello attuale. |
| «Dammi un indizio» | Chiede un indizio di livello 1 e lascia invariata la scelta del livello nel pannello. |
| «Spiegami la mossa» o «Spiega la mossa» | Spiega l’ultima mossa confermata. In Analisi libera spiega la prima candidata e in Revisione analizza la riga selezionata. |
| «Ripeti la mossa» | Ripete l’ultima mossa confermata della partita. |
| «Analizza la posizione» o «Quali sono le mosse migliori?» | Chiede le candidate nella modalità corrente. |
| «Come sta andando la partita?» | Chiede una valutazione dalla prospettiva del colore al tratto. In Revisione vale la mossa selezionata. |
| «A chi tocca?» | Legge il turno o il risultato della partita. |
| «Attiva allenatore» o «Disattiva allenatore» | Cambia lo stato del pannello Allenatore. |
| «Interrompi la voce» | Interrompe le risposte vocali in attesa. Durante la riproduzione usa il pulsante **Interrompi voce** e poi riprendi a parlare. |

Il filtro accetta la frase completa quando ogni parola raggiunge una confidenza Vosk di almeno 0,82. Frasi incerte o sconosciute vengono mostrate senza eseguire azioni. L’anteprima gestisce esclusivamente lettura della partita, allenamento e controllo della voce. Gioca dalla scacchiera o con i comandi già presenti in RoboChess. I comandi vocali espliciti all’allenatore ricevono una risposta anche se la lettura automatica delle spiegazioni è disattivata.

La prova software ha usato sintesi in memoria, Vosk reale su frasi sintetiche e un microfono simulato per il ciclo di pressione e rilascio. L’ascolto con il microfono e la riproduzione sugli altoparlanti vanno verificati dall’utilizzatore. [Rapporto delle prove](../prove/TEST_REPORT.md)
