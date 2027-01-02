# Kontextkarta för DJ Piggvar

DJ Piggvars domän är delad i sju avgränsade kontexter (constitution VIII). Varje kontext är ett
paket under `src/djpiggvar/` med lagren `doman`, `tillampning` och `adaptrar`. Begreppen finns i
[ordlista.md](./ordlista.md). Besluten bakom kartan finns i research R27 i
`specs/001-webbplats-pris-bokning/research/R27-domandriven-design.md`.

## Kontexter

| Kontext | Paket | Typ | Ansvar |
|---------|-------|-----|--------|
| Prissättning | `prissattning` | Kärndomän | Räknar fram ett prisförslag från prisregler, resezoner och kommunkoppling. Det som skiljer DJ Piggvar från konkurrenterna |
| Förfrågningar | `forfragningar` | Stöddomän | Tar emot och sparar bokningsförfrågningar, skyddar mot dubbletter och missbruk, raderar efter lagringstiden |
| Utskick | `utskick` | Generisk | Skickar mejlen till DJ Piggvar och besökaren när en förfrågan har tagits emot |
| Innehåll | `innehall` | Generisk | Redaktionellt innehåll från Sanity (eller ögonblicksbilden), översatt till domänens begrepp |
| Webbplats | `webbplats` | Stöddomän | Bygger de statiska sidorna, strukturerad data, sitemap och `llms.txt` från Innehåll, Prissättning och Företaget |
| Företaget | `foretaget` | Stöddomän | Zappiamo AB:s uppgifter som ska visas på sajten och i mejlen |
| Trafikvakt | `trafikvakt` | Generisk | Kontrollerar trafiken till sajten, larmar och stänger den vid en attack (FR-062). Har ingen relation till de andra kontexterna |

Utöver kontexterna finns:
- `gemensamt`: en liten delad kärna med värdeobjektet `Organisationsnummer` och teknik som
  alla delar: språkfiler, Jinja2-miljön, loggning och begränsning av anrop.
- `ingangar`: kompositionsroten. Lambda-hanterare, kommandon och den lokala servern kopplar
  ihop användningsfall med adaptrar. Ingen affärslogik ligger här.

## Relationer

```text
  ┌──────────────┐   Prisförslag (publicerat språk)   ┌───────────────┐
  │ Prissättning │ ─────────────────────────────────> │ Förfrågningar │
  │   (kärna)    │                                    │    (stöd)     │
  └──────┬───────┘                                    └───────┬───────┘
         │ Prisförslag, Prisregler                            │ ForfraganMottagen
         │ (publicerat språk)                                 │ (domänhändelse)
         ▼                                                    ▼
  ┌──────────────┐   Foretagsuppgifter   ┌───────────┐  ┌───────────────┐
  │  Webbplats   │ <──────────────────── │ Företaget │─>│    Utskick    │
  │    (stöd)    │                       │  (stöd)   │  │  (generisk)   │
  └──────────────┘                       └───────────┘  └───────────────┘
         ▲
         │ Sida, DjProfil, Omdome ... (publicerat språk)
  ┌──────┴───────┐
  │   Innehåll   │ ── skyddslager (ACL) ──> Sanity (extern)
  │  (generisk)  │
  └──────────────┘
```

| Uppströms → nedströms | Mönster | Vad som går över gränsen |
|-----------------------|---------|--------------------------|
| Prissättning → Förfrågningar | Publicerat språk | `berakna_prisforslag()`, `Prisforslag` (oföränderligt) och `Prisberakning.anpassa` (tar bort tillval för en eventtyp utan tillval, FR-060). Förfrågningar räknar alltid om priset själv vid inskick |
| Prissättning → Webbplats | Publicerat språk | `Prisforslag` för prisexempel, `radtext_for` för prisradernas text och läsning av `Prisregler` för prisavsnitt, platshållare och `llms.txt` |
| Förfrågningar → Utskick | Domänhändelse | `ForfraganMottagen` (referens). Utskick läser förfrågan via en port och känner inte till DynamoDB-schemat |
| Företaget → Webbplats, Utskick | Publicerat språk | `Foretagsuppgifter` (oföränderligt) |
| Prissättning → Utskick | Publicerat språk | `Kommunkoppling` (kommunens namn i mejlen, T241), `Prisregler` och `radtext_for` (texten till prisraderna). Syns inte i bilden |
| Innehåll → Webbplats | Publicerat språk | Frysta dataclasses per dokumenttyp |
| Sanity → Innehåll | Skyddslager (anticorruption layer) | Sanitys JSON översätts i `innehall/adaptrar/sanity.py`. Inget Sanity-begrepp läcker förbi adaptern |
| AWS SES → Utskick, DynamoDB → Förfrågningar | Portar och adaptrar | Kan bytas utan att domänen ändras (reversibilitet) |

## Regler som arkitekturkontrollen tillämpar

Kontrollen körs med import-linter i CI (research R27):

1. `*/doman` importerar bara standardbiblioteket, sin egen kontexts `doman` och `gemensamt.doman`.
   Undantag: under `if TYPE_CHECKING:` får domänen namnge en annan kontexts typer via dess
   publicerade modul, till exempel `Prisforslag` i aggregatet `Bokningsforfragan`. De importerna
   körs aldrig, och import-linter bortser från dem (`exclude_type_checking_imports`).
   Inställningen gäller alla kontrakt, inte bara domänen, så kontrollen ser inga importer under
   `TYPE_CHECKING` någonstans. Därför gäller samma regel överallt: en sådan import får bara gå
   till en annan kontexts publicerade modul eller till ett lager som en vanlig import får nå.
   Granskningen kontrollerar det.
2. `*/tillampning` importerar inte `adaptrar` eller `ingangar`.
3. En kontext importerar bara en annan kontext via dess publicerade modul (`<kontext>/__init__.py`), aldrig dess interna lager.
4. `prissattning` importerar ingen annan kontext.
5. Bara `ingangar` får importera adaptrar från flera kontexter.
6. Lambdorna (`ingangar.lambda_api`, `ingangar.lambda_utskick` och `ingangar.lambda_trafikvakt`)
   importerar aldrig `innehall`,
   inte heller indirekt, så att kalkylatorn och bokningsförfrågan fungerar när CMS:et inte går
   att nå (FR-031, US4-8). Sidan Pris och boka, som API:t också renderar, har därför egna värden
   för tillvalens texter och foton (`Tillvalsbeskrivning` och `Foto`), som bygget fyller i.
