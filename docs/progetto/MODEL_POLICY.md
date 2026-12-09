# Profili Codex

La politica dei modelli di sviluppo si applica anche all’aggiornamento della visione. Per i modelli scacchistici locali, usa il manifesto dei pesi e il profilo immutabile descritti in [Profili di analisi](../visione/PERFORMANCE_PROFILES.md) e [Fonti dei modelli](../visione/MODEL_SOURCES.md).

La nuova sessione usa GPT-6.2 Sol medio come coordinatore. Svolge direttamente le attività che può completare da solo. Quando la delega serve, usa un solo sottoagente alla volta, senza deleghe annidate. Il catalogo locale di Codex CLI 0.171.0-alpha.13.2 espone tutti e tre i modelli richiesti e i livelli assegnati.

| Profilo | Modello | Ragionamento | Impiego |
|---|---|---|---|
| economy | GPT-6 Luna | Basso | Documenti, ricerca nei file e log |
| developer | GPT-6.2 Sol | Medio | Sviluppo, GUI, Stockfish e test |
| advanced | GPT-6.2 Sol | Alto | Robotica, simulazione, cinematica e visione |
| specialist | GPT-6.2 Astra | Alto | Ostacolo verificato con Sol e autorizzazione esplicita dell'utente |

Selezionare il profilo minimo adeguato prima di ogni attività. Le istruzioni del progetto guidano la scelta. La configurazione di progetto di una sessione attendibile si applica quando la sessione viene inizializzata. Il modello e il ragionamento della chat già attiva dipendono dalle impostazioni dell'app. Dove la selezione del profilo manca, proseguire con Sol e chiedere il cambio manuale soltanto se serve. Non acquistare crediti e non usare API a pagamento. Leggere soltanto i file pertinenti, riusare il codice e passare da prove mirate alla regressione completa al termine delle milestone. [Guida ufficiale ai sottoagenti](https://developers.openai.com/codex/subagents)

Verifica 0.2.0: `codex debug models` conferma identificativi e livelli. Un solo sottoagente Sol alto ha sviluppato il viewport, con il resto coordinato direttamente. Astra è rimasto riservato alle escalation autorizzate.

Per la 0.3.0 è stata usata una sola delega Sol alta per la ricerca cinematica. Il coordinamento, l'inventario, la campagna, la GUI e la verifica di rilascio sono svolti direttamente. I profili locali sono stati verificati con `codex debug models`.

Per la 0.4.0 le attività di implementazione, campagne e prove sono state svolte direttamente. Le elaborazioni ottiche e Stockfish sono eseguiti con librerie locali, su CPU.
