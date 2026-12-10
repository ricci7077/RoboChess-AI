# ADR 0002 · Scrittura atomica con nuovo tentativo limitato su Windows

- **Stato:** accettata, 10 dicembre 2026 (BUG-016).
- **Contesto:** `game.write_json` scrive su un file temporaneo e lo sostituisce con `os.replace`. Su Windows
  antivirus e indicizzazione aprono per pochi millisecondi i file appena scritti; `os.replace` fallisce allora
  con `PermissionError` (2–3 casi su 300 salvataggi misurati).
- **Decisione:** ripetere solo `os.replace`, solo per `PermissionError`, con sette attese crescenti
  (1,38 s in totale), poi sollevare l'errore. Il file precedente resta intatto finché la sostituzione non
  riesce.
- **Alternative scartate:** scrittura diretta sul file finale (non atomica, rischio di file troncati);
  attese illimitate (blocco dell'interfaccia); ignorare l'errore (falso successo).
- **Conseguenze:** nel caso peggiore il salvataggio attende 1,38 s prima di segnalare l'errore.
