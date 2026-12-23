# AI-mätningen (SC-011)

Månatlig logg över hur AI-assistenter svarar på frågorna i [ai-fragor.md](./ai-fragor.md).
Målet (SC-011): inom 6 månader efter lansering nämns DJ Piggvar i minst hälften av svaren, och
när priset nämns stämmer det med `config/prisregler.toml`.

Mätningen görs manuellt, eftersom svaren beror på konto, plats och tid (research R26). Den
första mätningen görs i T138, när sajten är i produktion.

## Så fylls loggen i

1. Kopiera mallen nedan och lägg den överst under "Mätningar", med datumet i rubriken.
2. Ställ frågorna enligt [ai-fragor.md](./ai-fragor.md), en ny konversation per fråga.
3. Fyll i en rad per fråga och assistent:
   - **Nämns**: `ja` om DJ Piggvar nämns i svaret, annars `nej`.
   - **Pris**: `rätt` om priset stämmer med prisreglerna, `fel` om det inte stämmer (skriv vad
     som sades under "Noteringar"), `–` om inget pris för DJ Piggvar nämns.
   - **Källor**: de webbplatser som citeras, till exempel `djpiggvar.zappiamo.se/dj-linkoping-och-ostergotland/`
     eller `eventzone.se`. Skriv `–` om inga källor visas.
4. Räkna ut summan: andel svar där DJ Piggvar nämns (av 40), och antal felaktiga priser.

## Mall

```markdown
### ÅÅÅÅ-MM-DD

Mätt av: <namn>. Plats: <ort, eller VPN/annat land>. Avvikelser: <inga, eller vad>.

| Fråga | Assistent | Nämns | Pris | Källor |
|-------|-----------|-------|------|--------|
| F1 | ChatGPT | | | |
| F1 | Claude | | | |
| F1 | Gemini | | | |
| F1 | Perplexity | | | |
| F2 | ChatGPT | | | |
| … | … | | | |
| F10 | Perplexity | | | |

**Summa:** DJ Piggvar nämns i __ av 40 svar (__ %). Mål: minst 50 %.
Felaktiga priser: __. Mål: 0.

**Noteringar:** felaktiga uppgifter, konkurrenter som nämns ofta, källor som borde
förbättras.
```

## Mätningar

Inga mätningar än. Den första görs i T138 efter lanseringen.
