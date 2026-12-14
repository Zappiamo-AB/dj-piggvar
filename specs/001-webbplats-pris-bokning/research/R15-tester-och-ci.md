# R15. Tester och CI

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**:

| Nivå | Verktyg | Vad |
|------|---------|-----|
| Enhet | pytest, pytest-cov (`--cov-branch`, krav 100 % för `prissattning/doman/`) | Prislogik med tabelldrivna tester, validering, referensnummer, mejlinnehåll |
| Egenskaper | Hypothesis | Invarianter för prislogiken (raderna summerar till totalen, momsen är exakt 25 %, ingen negativ summa) |
| Integration | pytest + moto | API-hanterare mot DynamoDB och SES i minnet: spara, dubbletter, begränsning, utskick, omförsök |
| End-to-end | pytest-playwright | Hela flöden i webbläsare mot `dist/` och en lokal utvecklingsserver. Körs med och utan JavaScript |
| Tillgänglighet | axe-core i pytest-playwright | Varje byggd sida och kalkylatorns svar efter en beräkning, i båda temana, mot WCAG 2.1 AA (T133) |
| Sajt | pytest | Sitemap, `llms.txt`, unika titlar, kanoniska URL:er, JSON-LD (R12), inga hårdkodade färger i mallarna |
| Prestanda med mera | Lighthouse CI (`@lhci/cli`) | Alla sidor ≥ 95 i fyra kategorier, mobilprofil |
| Infrastruktur | `cdk synth`, CDK assertions-tester | Rätt resurser, behörigheter och TTL |
| Kodhälsa | ruff, mypy --strict, tsc --strict, Biome, CodeScene (GitHub-app) | Grindar enligt constitution III |
| Arkitektur | import-linter | Lager och kontextgränser enligt constitution VIII (R27) |
| Sanity | pytest mot testprojektet i Sanity, `sanity documents validate` | Utkast, publicering, innehållsfel och DJ-sidor mot ett riktigt Content Lake (R31) |

Varje acceptanstest namnges med scenariots id, till exempel `test_us1_s3_resa_inom_ostergotland`,
så att spårbarheten syns i testrapporten.

**Innehåll i tester** (revision 2): Tester av kod på PR:er bygger sajten från en fast
ögonblicksbild av innehållet i `tests/data/innehall/`. Då beror resultatet inte på vad
redigerarna har publicerat. Publiceringsflödet (R19) kör sajttesterna och Lighthouse mot det
riktiga innehållet. Tester mot Sanity körs i ett eget arbetsflöde mot ett separat testprojekt
(R31).

**Nätverkstest för FR-040 och SC-010**: Playwright laddar varje sida och kontrollerar att inga
anrop görs till andra värdar än sajten. Testet klickar sedan på Spela och kontrollerar att
bara den valda musiktjänsten anropas.

Pipeline: `ci.yml` på varje PR (allt ovan). `deploy.yml` vid merge till `main`: `cdk deploy`,
synk till S3, CloudFront-invalidering och ett röktest mot produktion. AWS nås via OIDC och en
roll som bara får göra det som deploy kräver.

**Motivering**: Python-verktyg där det går, så att ägaren läser ett språk. Playwright finns för
Python. Lighthouse CI är Node-baserat men körs bara i CI via `npx`.
