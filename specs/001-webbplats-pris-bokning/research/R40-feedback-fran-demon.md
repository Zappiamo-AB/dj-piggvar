# R40. Feedback från demon av bokningen (beslut 2026-12-18)

[Tillbaka till indexet](../research.md)

Ägaren och DJ:arna provade bokningen i produktion 2026-12-18 (T081). Besluten gäller spec
revision 8.

- **Rökmaskin** är ett tillval utan pris, som silent disco (FR-004). Den hyrs in och bekräftas i
  DJ Piggvars svar. Den räknas in i frakten (`utloser_frakt`). Totalsumman märks "exklusive
  rökmaskin", och väljs också silent disco märks den med båda (US1-13).
- **Svarstiden** är "oftast inom 1–3 dagar" i stället för 48 timmar (FR-049), vid formuläret och
  i bekräftelsemejlet.
- **Ingen förvald eventtyp** på Pris och boka (US1-11). En förvald eventtyp gjorde att besökare
  skickade fel eventtyp utan att märka det. Eventsidorna och länken i bekräftelsemejlet fyller
  fortfarande i eventtypen (US3, FR-057).
- **Text och foto för tillvalen** i kalkylatorn kommer från `tillval_text` i CMS:et
  (FR-050, `contracts/innehallsmodell.md`), inte från `content/sv/ui.toml`, så att DJ Piggvar
  kan byta text och bild utan en PR. Fotona finns inte än, och ett tillval utan foto visar bara
  texten (US1-12).
- **Webbläsarens bakåtknapp** i formulärets steg (US2-13) gör samma sak som knappen *Tillbaka*.
  Med JavaScript läggs varje steg i webbläsarens historik. Utan JavaScript visas alla steg på
  samma sida.

**Begränsningar som ägaren godtog 2026-12-18**:
- Texterna och fotona för tillvalen kommer från ögonblicksbilden tills Sanity är kopplat (US4,
  T107 och T110). Porten för innehållet har redan `tillvalstexter()`.
- Sidan som API:t svarar med utan JavaScript, när något i kalkylatorn är fel, visar tillvalen
  utan text och foto. Lambdan läser inte CMS:et (FR-031). Den byggda sidan har dem.
- Texterna för tillvalen i ögonblicksbilden är neutrala och bygger bara på specen (FR-004,
  R40), utan foton och utan påståenden om verksamheten. DJ Piggvar byter ut dem i CMS:et.

**Vem som skriver vad**: arbetet görs i en autonom session (research R34), utom rökmaskinen.
Den ändrar `config/prisregler.toml`, som en autonom session inte får skriva, så den görs först
av `testskrivare` och `implementerare` i huvudagentens session (T263).

**Alternativ som övervägdes**: texterna för tillvalen i `content/sv/ui.toml` (enklare, men varje
ändring kräver en PR), och en förvald eventtyp som är märkt "Välj" (samma sak som en tom rad men
otydligare för skärmläsare).
