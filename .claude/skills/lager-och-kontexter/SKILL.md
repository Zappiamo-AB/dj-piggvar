---
name: "lager-och-kontexter"
description: "Var kod hör hemma i DJ Piggvar: avgränsade kontexter, lagren doman, tillampning och adaptrar, publicerade moduler och arkitekturkontrollen. Förladdas hos implementeraren och utforskaren."
user-invocable: false
---

# Lager och kontexter

Kraven står i konstitutionen, princip VIII (`.specify/memory/constitution.md`), och i regel 6
och 7 i `CLAUDE.md`. Kontexterna, deras ansvar och relationer står i
`docs/doman/kontextkarta.md`, och begreppen i `docs/doman/ordlista.md`. Läs dem där. Den här
skillen säger hur du hittar rätt plats för koden.

## Var hör koden hemma?

Koden ligger i `src/djpiggvar/<kontext>/<lager>/`. Fråga i den här ordningen:

1. **Vilken kontext äger begreppet?** Slå upp det i ordlistan och kontextkartan. Finns
   begreppet inte i ordlistan är det ett nytt begrepp, och det ska in där i samma PR. Säg
   det till huvudagenten, som skriver ordlistan.
2. **Vilket lager?**

   | Lager | Här ligger | Får importera |
   |-------|-----------|---------------|
   | `doman` | Värdeobjekt, entiteter, aggregat och regler. Ren Python | Standardbiblioteket, kontextens egen `doman` och `gemensamt.doman` |
   | `tillampning` | Användningsfall och portar (protokoll som adaptrarna uppfyller) | `doman`, och andra kontexter via deras publicerade modul |
   | `adaptrar` | DynamoDB, SES, Sanity, HTTP och filer. Uppfyller portarna | `tillampning` och `doman` |

3. **Kopplar koden ihop ett användningsfall med adaptrar?** Då hör den hemma i `ingangar/`
   (Lambda-hanterare, kommandon, den lokala servern). Där ligger ingen affärslogik.
4. **Delas det av alla kontexter?** `gemensamt/` är litet med avsikt. Lägg något där bara om
   det redan används av minst två kontexter och inte är ett domänbegrepp som en av dem äger.

## Mellan kontexter

- En kontext når en annan bara genom dess publicerade modul, `<kontext>/__init__.py`.
  Behöver du något som inte är publicerat där läggs det till i den modulen. Importera inte
  ur ett inre lager.
- Reglerna som kontrolleras står under *Regler som arkitekturkontrollen tillämpar* i
  kontextkartan. Kontrakten finns i `pyproject.toml` under `[tool.importlinter]`.
- `make arkitektur` kör kontrollen, och `make check` kör den tillsammans med resten. Ett
  brutet kontrakt rättas genom att flytta koden eller vända beroendet med en port, inte
  genom att ändra kontraktet.

## Namn

Kodnamn är på svenska enligt ordlistan, utan å, ä och ö: `prisforslag`, `forfragan`. Använd
ordlistans ord, inte en synonym och inte det engelska ordet.

## Utanför `src/`

Systemtexter ligger i `content/sv/ui.toml`, priser i `config/prisregler.toml`, mallar i
`templates/` och skript i `scripts/`. Skripten som är hooks använder bara standardbiblioteket.
