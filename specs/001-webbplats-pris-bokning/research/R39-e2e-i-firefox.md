# R39. End-to-end-testerna i Firefox (beslut 2026-12-17)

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

**Skäl**: Firefox har en egen motor (Gecko), skild från Chromium och WebKit, och en del
besökare använder den på datorn. Fel i CSS, formulär och skript som bara syns i Gecko fångas
annars inte förrän en besökare hittar dem.

**Kostnad**: e2e-steget i CI tar ungefär dubbelt så lång tid. Ingen ny tjänst och inget nytt
beroende, bara en webbläsare till i Playwright, som redan är ett beroende.
