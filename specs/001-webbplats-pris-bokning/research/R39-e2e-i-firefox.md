# R39. End-to-end-testerna i Firefox och tidsgränser för testerna (beslut 2026-12-17)

Del av [research för 001-webbplats-pris-bokning](../research.md).

Ägaren frågade 2026-12-17, under arbetet med issue #125, vilka webbläsare Playwright-testerna
körs i, och sa: *"Jag vill att e2e-testerna körs på Firefox också."* Svaren på följdfrågorna
står ordagrant i kursiv stil.

**Läget före beslutet**: `make install` och CI (`.github/actions/playwright/action.yml`)
installerar Chromium och WebKit. Testerna anger ingen webbläsare, så pytest-playwright kör dem i
sitt förval Chromium. Bara `tests/e2e/test_mobil.py` väljer själv WebKit (iPhone 13) och
Chromium (Pixel 7) för SC-012.

**Beslut**:

1. *"Alla i Chromium och Firefox"*: varje e2e-test som använder Playwrights `page` körs i
   Chromium och Firefox. Mobiltestet körs som i dag i Chromium och WebKit, eftersom Playwrights
   Firefox inte kan efterlikna en mobil (`isMobile` stöds inte). SC-012 ändras inte.
2. *"I PR:en för #125"*: ändringen görs i samma PR som länkarna och de obligatoriska fälten
   (T252, T253), så att de nya testerna för US2-12 och US3-9 körs i Firefox från början.
3. Webbläsarna väljs på ett ställe, med `--browser chromium --browser firefox` i pytests
   inställningar, så att `make e2e`, CI och granskningsunderlaget kör samma uppsättning.
   Firefox installeras i `make install` och i `.github/actions/playwright/action.yml`, med samma
   cache som de andra webbläsarna.
4. Skärmbilderna i granskningsunderlaget (`bevis`, research R30) tas bara i Chromium, så att
   underlaget har en bild per scenario som förut. Huvudagentens val, eftersom en andra bild av
   samma slutläge inte hjälper granskaren.
5. *"Skapa också en övergripande time-out-mekanism för playwright-testerna"* (ägaren
   2026-12-17, efter att `make e2e` med Firefox hade hängt i över två timmar utan att något
   test föll). Playwrights egna gränser (30 s för klick, väntan och `expect`) gäller inte
   `page.evaluate`, start och stängning av webbläsaren eller fixturerna, och CI-jobben hade
   ingen gräns (GitHubs förval är 6 timmar). Mekanismen har två lager:
   - en tidsgräns per test med pytest-timeout (nytt utvecklingsberoende, R17), satt i
     pytests inställningar så att den gäller `make e2e`, `make check` och CI. Ett test som
     når gränsen fäller sig självt med namn och stackspår, och körningen går vidare. Fixturer
     som bygger sajten en gång per körning får räknas in, så gränsen sätts så att bygget ryms;
   - `timeout-minutes` på varje jobb i `.github/workflows/` som kör tester, som ett yttre skydd
     om pytest själv hänger.

**Skäl**: Firefox har en egen motor (Gecko), skild från Chromium och WebKit, och en del
besökare använder den på datorn. Fel i CSS, formulär och skript som bara syns i Gecko fångas
annars inte förrän en besökare hittar dem.

**Kostnad**: e2e-steget i CI tar ungefär dubbelt så lång tid. Ingen ny tjänst. Firefox är en
webbläsare till i Playwright, som redan är ett beroende. Tidsgränsen kräver ett nytt
utvecklingsberoende, pytest-timeout (R17), som inte följer med i Lambdan.
