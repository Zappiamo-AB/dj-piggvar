# R27. Domändriven design (constitution VIII)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Strategisk DDD och lätt taktisk DDD.

- **Avgränsade kontexter**: Prissättning (kärna), Förfrågningar, Webbplats och Företaget
  (stöd), Utskick och Innehåll (generiska). Kontextkartan och relationerna finns i
  `docs/doman/kontextkarta.md`, och ordlistan i `docs/doman/ordlista.md`.
- **Lager per kontext**: `doman` (ren Python, inga beroenden utöver standardbiblioteket och
  `gemensamt.doman`), `tillampning` (användningsfall och portar som `typing.Protocol`) och
  `adaptrar` (DynamoDB, SES, Sanity, TOML, JSON, HTTP-indata med Pydantic, Jinja2).
  Kompositionsroten `ingangar/` kopplar ihop dem i Lambda-hanterarna, kommandona och den lokala
  servern.
- **Taktiska mönster som används**:
  - *Värdeobjekt* (frysta dataclasses som validerar sig själva i `__post_init__`): `Prisforfragan`,
    `Prisforslag`, `Prisrad`, `Belopp`, `Organisationsnummer`, `Referens`, `Kontaktuppgifter`,
    `Faktureringsuppgifter`, `Eventuppgifter`, `Foretagsuppgifter`.
  - *Ett aggregat*: `Bokningsforfragan`, med invarianterna i data-model.md §5a. Det skapas bara
    via fabriken `Bokningsforfragan.ta_emot(...)`, som tar emot ett prisförslag som
    användningsfallet har räknat om.
  - *En domänhändelse*: `ForfraganMottagen`. Den uppstår när aggregatet sparas. I drift bär
    DynamoDB Streams händelsen (research R6), och adaptern `utskick/adaptrar/dynamodb_strom.py`
    översätter en `INSERT` till händelsen innan användningsfallet `skicka_bekraftelser` anropas.
    Lokalt och i tester anropas användningsfallet direkt.
  - *Portar*: `ForfraganRepository` (spara, hämta, uppdatera mejlstatus), `Begransning`,
    `Klocka`, `MejlSandare`, `InnehallsKalla`, `PrisregelKalla` och `KommunKalla`. En port per
    behov, inga generiska repositories.
  - *Skyddslager*: Sanitys JSON översätts till Innehålls värdeobjekt i en enda adapter.
- **Publicerat språk**: varje kontext exporterar sina publika typer och funktioner i
  `<kontext>/__init__.py`. Andra kontexter importerar bara därifrån.
- **Arkitekturkontroll**: import-linter med kontrakten i `docs/doman/kontextkarta.md` (lager,
  oberoende kontexter, bara publika moduler), kört i `ci.yml`.

**Motivering**: Prissättningen är kärnan och ska vara ren och testbar. Förfrågningarnas regler
(fakturering för företag, omräknat pris, raderingsdatum) är invarianter som ska vara omöjliga att
bryta. Portar gör AWS och Sanity utbytbara, vilket matchar reversibilitet i R28. Lagren och
kontrollen gör strukturen synlig för en granskare som inte är Python-expert.

**Alternativ som övervägdes**:
- *Full taktisk DDD* (repositories för alla entiteter, domäntjänster, händelsebuss, CQRS för
  sajtbygget): mer kod och fler lager än en sajt med en kärnberäkning och ett aggregat behöver.
  Valdes bort av ägaren.
- *Bara strategisk DDD*: namn och paket följer kontexterna, men regler kan läcka in i
  hanterare och adaptrar. Valdes bort av ägaren.
- *Ruff `flake8-tidy-imports`* som enda kontroll (revision 1): klarar förbud mot enskilda
  importer men inte lager och kontextgränser.
