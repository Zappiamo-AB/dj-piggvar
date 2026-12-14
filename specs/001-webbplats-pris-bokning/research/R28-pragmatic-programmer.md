# R28. The Pragmatic Programmer (constitution VIII)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Principerna tillämpas så här i projektet.

| Princip | Tillämpning |
|---------|-------------|
| DRY | En källa per kunskap: `config/prisregler.toml` (priser), `config/foretag.toml` (företagsuppgifter), `content/sv/ui.toml` (systemtexter), CMS:et (redaktionellt innehåll), Jinja2-mallarna (markup för sidor, HTML-svar och mejl), `docs/doman/ordlista.md` (begrepp). Prisuppgifter i texter genereras från prisreglerna |
| Ortogonalitet | Kontexterna och lagren i R27. En ändring av mejlinnehåll rör bara Utskick, en prisändring bara konfigurationen |
| Reversibilitet | AWS-tjänster och Sanity ligger bakom portar. Att byta SES, DynamoDB eller Sanity kräver en ny adapter, inte en ny domän |
| Spårljus (tracer bullets) | Skiva 0 bygger hela kedjan tunt: statisk sida → CloudFront → HTTP API → Lambda → Prissättning (bara grundpaketet) → svar på sidan, driftsatt i produktion. Senare skivor fyller på kedjan. Samma sak för publiceringsflödet i skiva 6 |
| Design by contract | Värdeobjekt och aggregatet kontrollerar förvillkor och invarianter när de skapas. Pydantic i adaptrarna översätter fel till fel per fält. Egenskapstester med Hypothesis kontrollerar eftervillkoren för `berakna_prisforslag` |
| Inga krossade fönster | CI tillåter inga varningar från ruff, mypy, tsc, Biome, import-linter eller Lighthouse. En tillfällig lösning får en uppgift i `tasks.md` i samma PR |
| Programmera inte av en slump | Varje acceptansscenario har ett test som har fallerat först (constitution II) |
| Automatisering | Bygge, tester, driftsättning, publicering, säkerhetskopior och IndexNow är arbetsflöden. Manuella steg finns bara för konton och DNS hos externa leverantörer och är dokumenterade |
| Ren text | Prisregler, företagsuppgifter, språkfiler, ordlista och kontextkarta är text i repot |
| Tillräckligt bra mjukvara | Spec och YAGNI (constitution VII) bestämmer omfattningen. Inget byggs för behov som inte finns i specen |

**Motivering**: Principerna stärker det som constitution redan kräver och gör det granskningsbart
i varje PR.
