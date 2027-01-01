# Data Model: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Fas**: 1 (Design) | **Datum**: 2026-12-12 | **Plan**: [plan.md](./plan.md)

Entiteterna kommer från specens avsnitt *Key Entities*. Fältnamnen är på svenska i
konfiguration och API, och samma namn används i Python-koden.

Revision 2 lägger till det redaktionella innehållet i CMS:et (avsnitt 7). Avsnitt 1–6 är
oförändrade, eftersom priser och förfrågningar aldrig ligger i CMS:et (FR-032, FR-033).

**Kontexter och taktiska mönster** (constitution VIII, research R27). Begreppen finns i
`docs/doman/ordlista.md`.

| Avsnitt | Entitet | Kontext | Mönster |
|---------|---------|---------|---------|
| 1 | Prisregler, Tillval, Zon | Prissättning | Värdeobjekt |
| 2 | Kommunkoppling | Prissättning | Värdeobjekt |
| 3 | Prisforfragan | Prissättning | Värdeobjekt |
| 4 | Prisforslag, Prisrad | Prissättning | Värdeobjekt, publicerat språk |
| 5 | Bokningsforfragan | Förfrågningar | Aggregat (invarianter i 5a), med värdeobjekten Referens, Kontaktuppgifter, Faktureringsuppgifter och Eventuppgifter |
| 5 | Mejlutskick (statusfälten) | Utskick | Entitet inom posten, ändras bara via porten `ForfraganRepository` |
| 5b | ForfraganMottagen | Förfrågningar | Domänhändelse |
| 6 | DynamoDB-tabellen | Adaptrar i Förfrågningar, Utskick och gemensamt | Lagring, inte domän |
| 7 | Redaktionellt innehåll | Innehåll | Värdeobjekt bakom ett skyddslager |
| 8 | Foretagsuppgifter | Företaget | Värdeobjekt |

```text
Prisregler ──┐
             ├──> berakna_prisforslag(Prisforfragan) ──> Prisforslag
Kommunkoppling ┘                                            │
                                                            ▼
                                Bokningsforfragan (kontakt + event + Prisforslag)
                                         │ sparas i DynamoDB
                                         ▼
                                Mejlutskick (status per mottagare)
```

---

## 1. Prisregler (konfiguration)

Fil: `config/prisregler.toml`. Kontrakt: [contracts/prisregler.schema.json](./contracts/prisregler.schema.json).
Läses en gång när Lambdan startar och när bygget kör.

| Fält | Typ | Regel |
|------|-----|-------|
| `valuta` | text | Alltid `"SEK"` |
| `momssats_procent` | heltal | 0–100. I dag 25 |
| `grundpaket.pris` | heltal (kr exkl. moms) | > 0. I dag 3 200 |
| `grundpaket.ingaende_timmar` | heltal | ≥ 1. I dag 3 |
| `grundpaket.ingar` | lista av text-id | Det som ingår (DJ, DJ-bänk). Texterna finns i språkfilen |
| `timmar.min` / `timmar.max` | heltal | `min` = `grundpaket.ingaende_timmar`, `max` ≥ `min`. I dag 3 och 12 |
| `timmar.pris_per_extra_timme` | heltal | ≥ 0. I dag 800 |
| `tillval[]` | lista | Se nedan. Ordningen i listan är visningsordningen |
| `zoner[]` | lista | Se nedan. Utvärderas i ordning, första träff gäller |
| `eventtyper[]` | lista av id | `brollop`, `foretagsfest`, `fodelsedag`, `student`, `klubb`, `privatfest` |
| `eventtypregler[]` | lista, valfri | Se nedan. Egna regler för en eventtyp. I dag bara `klubb` (FR-060, R52) |

**Tillval**

| Fält | Typ | Regel |
|------|-----|-------|
| `id` | text | Unikt. `toppar`, `baslada`, `discoljus`, `stroboskop`, `mikrofon`, `mixer`, `silent_disco` |
| `pris` | heltal eller saknas | Saknas = "pris på förfrågan" (silent disco) |
| `kraver` | lista av tillvals-id | Varje id måste finnas. Inga cykler. `baslada` kräver `toppar` |
| `utloser_frakt` | sant/falskt | Om tillvalet räknas som utrustning för frakt. I dag sant för alla |

**Zon**

| Fält | Typ | Regel |
|------|-----|-------|
| `id` | text | `linkoping`, `ostergotland`, `goteborgsregionen`, `ovriga_sverige` |
| `kommuner` | lista av fyrsiffriga kommunkoder | Tom bara för den sista zonen, som fångar allt annat |
| `pris` | heltal eller saknas | Saknas = "resekostnad lämnas i vårt svar" |
| `pris_med_utrustning` | heltal eller saknas | Om det finns: gäller i stället för `pris` när minst ett tillval med `utloser_frakt` är valt |
| `rad_text_id` | text | Id för radtexten i språkfilen, till exempel "Resa inom Östergötland" |
| `rad_text_id_med_utrustning` | text eller saknas | Radtext när `pris_med_utrustning` gäller, till exempel "Frakt av utrustning till Göteborgsregionen". Krävs när `pris_med_utrustning` finns |
| `visa_rad` | sant/falskt, standard sant | Falskt = ingen resarad i prisförslaget. I dag falskt bara för `linkoping` (FR-009) |

**Eventtypregler** *(revision 12, FR-060, R52)*

En eventtyp med egna regler använder sitt eget grundpaket och sina egna zoner i stället för de
allmänna. Timmarna (`timmar.min`, `timmar.max`, `pris_per_extra_timme`) är gemensamma.

| Fält | Typ | Regel |
|------|-----|-------|
| `eventtyp` | id | Finns i `eventtyper`. Högst en post per eventtyp. I dag `klubb` |
| `grundpaket` | som `grundpaket` ovan | Ersätter det allmänna. `ingaende_timmar` mellan `timmar.min` och `timmar.max`. För klubb 3 200 kr, 4 timmar, `ingar` bara DJ |
| `med_tillval` | sant/falskt | Falskt = inga tillval visas, och servern tar bort tillval som skickas. För klubb falskt |
| `zoner[]` | som `zoner[]` ovan, utan `pris_med_utrustning` | Ersätter de allmänna. Samma regler: utvärderas i ordning, den sista har tom kommunlista. För klubb: Linköping (0580) 0 kr utan rad, Göteborg och Mölndal (1480, 1481) 0 kr, övriga Östergötland och övriga Göteborgsregionen 500 kr, övriga Sverige utan pris |

**Valideringsregler för hela filen** (fel stoppar bygget och Lambdans start):
- Eventtypreglerna följer samma regler som de allmänna: priserna går jämnt upp med momsen, kommunkoderna är unika inom eventtypens zoner och text-id:na finns i språkfilen.
- Varje pris `p` uppfyller att `p × (100 + momssats_procent)` är delbart med 100 (R9).
- Varje kommunkod finns i högst en zon.
- Exakt en zon har tom `kommuner`, och den ligger sist.
- Alla text-id finns i `content/sv/ui.toml`. Text-id skrivs med punktnotation, till exempel
  `prisrader.resa_ovriga`. Tillvalens rader har id:t `prisrader.<tillval>`, och felet när ett
  krav inte är uppfyllt har id:t `fel.kraver.<tillval>`.

**Nuvarande zoner (FR-007)**

| Zon | Kommuner (kod) | `pris` | `pris_med_utrustning` |
|-----|----------------|--------|-----------------------|
| `linkoping` | 0580 | 0 | – |
| `ostergotland` | 0509, 0512, 0513, 0560, 0561, 0562, 0563, 0581, 0582, 0583, 0584, 0586 | 1 000 | – |
| `goteborgsregionen` | 1384, 1401, 1402, 1407, 1415, 1419, 1440, 1441, 1462, 1480, 1481, 1482, 1489 | 0 | 2 000 |
| `ovriga_sverige` | (alla andra, även `okänd`) | saknas | – |

---

## 2. Kommunkoppling (data)

Fil: `data/postnummer.json`, genererad av `scripts/bygg_postnummer.py` från GeoNames och
`config/postnummer_tillagg.toml` (se research R8).

| Fält | Typ | Regel |
|------|-----|-------|
| nyckel | text, 5 siffror utan mellanslag | `"58222"` |
| värde | text, 4 siffror eller `"okänd"` | SCB:s kommunkod |

Filen innehåller också `kalla`, `hamtad` (datum) och `antal`, och `kommuner` med kommunernas
namn från samma källa:

| Fält | Typ | Regel |
|------|-----|-------|
| nyckel | text, 4 siffror | SCB:s kommunkod, `"0581"` |
| värde | text | Kommunens namn, `"Norrköping"`. Visas i mejlen (`contracts/mejl.md`) |

Varje kommunkod i `postnummer` (utom `"okänd"`) har ett namn i `kommuner`.

**Normalisering av postnummer** (kantfall i specen): ta bort alla blanksteg. Resultatet ska vara
exakt 5 siffror. `"582 22"`, `"58222"` och `" 582 22 "` ger alla `"58222"`. Saknas postnumret
i filen gäller felet "postnumret finns inte" (US1-9).

---

## 3. Prisförfrågan (indata till beräkningen)

Python: `@dataclass(frozen=True) class Prisforfragan`. Skapas efter validering vid API-gränsen.

| Fält | Typ | Validering |
|------|-----|------------|
| `eventtyp` | text | En av `eventtyper` |
| `datum` | datum | ≥ dagens datum och ≤ dagens datum + 24 månader, båda i tidszonen Europe/Stockholm (US1-10) |
| `starttid` | tid (HH:MM) | 00:00–23:59. Ett event får pågå över midnatt |
| `timmar` | heltal | `timmar.min`–`timmar.max` |
| `postnummer` | text | Normaliserat enligt 2. Måste finnas i kommunkopplingen |
| `tillval` | mängd av tillvals-id | Varje id finns. Varje `kraver` är uppfyllt (US1-8). Dubbletter ignoreras |

Eventtyp, datum och starttid påverkar inte priset (FR-006). De valideras och följer med till
förfrågan.

---

## 4. Prisförslag (utdata från beräkningen)

Python: `@dataclass(frozen=True) class Prisforslag`. Skapas bara av den rena funktionen
`berakna_prisforslag(regler, kommunkoppling, forfragan)`.

| Fält | Typ | Beskrivning |
|------|-----|-------------|
| `rader` | lista av `Prisrad` | I ordningen grundpaket, extra timmar (om fler än ingående), tillval i konfigurationens ordning, resa |
| `summa_exkl_moms` | heltal | Summan av rader med belopp |
| `moms` | heltal | `summa_inkl_moms − summa_exkl_moms` |
| `summa_inkl_moms` | heltal | Summan av radernas `belopp_inkl_moms` |
| `exklusive_resa` | sant/falskt | Zonen saknar pris (US1-6) |
| `exklusive_tillval` | lista av tillvals-id | Valda tillval utan pris, i prisreglernas ordning (US1-7, US1-13). Varje ger märkningen "exklusive <tillval>". Ersätter `exklusive_silent_disco` (revision 8) |
| `kraver_kompletterande_offert` | sant/falskt | `exklusive_resa` eller ett valt tillval saknar pris (US2-4) |
| `zon` | zon-id | För mejlet till DJ Piggvar |
| `kommunkod` | text | För mejlet till DJ Piggvar |
| `prisversion` | text | Version av prisreglerna (R9) |

**Prisrad**

| Fält | Typ | Beskrivning |
|------|-----|-------------|
| `typ` | `grundpaket` \| `extra_timmar` \| `tillval` \| `resa` | |
| `id` | text | Tillvals- eller zon-id, eller grundpaketets id: `grundpaket`, eller `grundpaket_<eventtyp>` för en eventtyp med egna regler (FR-060) |
| `text_id` | text | Id för texten i språkfilen. Mallen sätter in antal, till exempel "2 extra timmar" |
| `antal` | heltal | Antal extra timmar, annars 1 |
| `belopp_exkl_moms` | heltal eller saknas | Saknas = "lämnas i vårt svar" |
| `belopp_inkl_moms` | heltal eller saknas | `belopp_exkl_moms × (100 + moms) / 100`, exakt heltal enligt R9 |

**Beräkningsregler** (varje regel får egna rader i testtabellen):

0. Eventtypregler: har eventtypen en post i `eventtypregler` används dess grundpaket och zoner
   i stället för de allmänna. Med `med_tillval = false` tas tillvalen bort ur förfrågan innan
   den kontrolleras, och förfrågan sparas utan dem (FR-060, R52).
1. Grundpaket: alltid en rad med `grundpaket.pris`.
2. Extra timmar: om `timmar > ingaende_timmar`, en rad med `antal = timmar − ingaende_timmar`
   och belopp `antal × pris_per_extra_timme`.
3. Tillval: en rad per valt tillval. Utan pris blir beloppet tomt.
4. Resa: zonen hittas via kommunkoden. Om zonen har `pris_med_utrustning` och minst ett valt
   tillval har `utloser_frakt` används det, annars `pris`. Extra timmar räknas inte som
   tillval. Raden visas även när beloppet är 0 kr (så att besökaren ser att resan ingår), med
   undantag för zoner med `visa_rad = false` (i dag `linkoping`), där raden utelämnas.
5. Moms och summor: enligt tabellen ovan. Rader utan belopp räknas inte med.

**Spårning till acceptansscenarier** (förväntat i testtabellen):

| Scenario | Indata | Summa inkl. moms | Flaggor |
|----------|--------|------------------|---------|
| US1-1 | 3 h, inga tillval, 582 22 | 4 000 (moms 800) | – |
| US1-2 | 5 h, toppar + baslåda, 582 22 | 7 875 | – |
| US1-3 | 3 h, inga tillval, 602 22 | 5 250 | – |
| US1-4 | 4 h, inga tillval, 431 30 | 5 000 | – |
| US1-5 | 3 h, toppar, 411 05 | 7 750 | – |
| US1-6 | 3 h, inga tillval, 111 20 | 4 000 | exklusive resa, kompletterande offert |
| US1-7 | 3 h, silent disco, 582 22 | 4 000 | exklusive silent disco, kompletterande offert |

> Beslut 2026-12-12 (ägaren): i Linköping visas ingen resarad. I övriga zoner med pris visas
> raden även när den är 0 kr (US1-4), så att besökaren ser att resan ingår. Se FR-009.

---

## 5. Bokningsförfrågan

Python: Pydantic-modell vid API-gränsen, `dataclass` i domänen. Sparas i DynamoDB.

**Indata från besökaren (FR-012, FR-013)**

| Fält | Typ | Obligatoriskt | Validering |
|------|-----|---------------|------------|
| `namn` | text | ja | 1–100 tecken efter trimning |
| `epost` | text | ja | Giltig e-postadress (syntax), högst 254 tecken |
| `telefon` | text | ja | 7–20 tecken, bara siffror, blanksteg, `+`, `-`, `(`, `)` |
| `kundtyp` | `privat` \| `foretag` | ja | |
| `foretagsnamn` | text | ja om `foretag` | 1–100 tecken |
| `organisationsnummer` | text | ja om `foretag` | `NNNNNN-NNNN` eller tio siffror, rätt kontrollsiffra (Luhn). Sparas som `NNNNNN-NNNN` |
| `fakturaadress` | text | ja om `foretag` | 1–300 tecken |
| `fakturareferens` | text | nej | Högst 100 tecken |
| `faktura_epost` | text | nej | Giltig e-postadress |
| `eventtyp`, `datum`, `starttid`, `timmar`, `tillval` | | ja (utom tillval) | Som i Prisförfrågan |
| `adress` | text | ja | 1–200 tecken (gata och ort) |
| `postnummer` | text | ja | Som i Prisförfrågan |
| `antal_gaster` | heltal | nej | 1–2 000 |
| `fritext` | text | nej | Högst 2 000 tecken |
| `samtycke` | sant | ja | Måste vara sant (FR-013) |
| `visad_summa_inkl_moms` | heltal eller saknas | nej | Används bara för att jämföra (R10) |
| `prisversion` | text | nej | Används bara för att jämföra (R10) |
| `webbplats` | text | – | Honeypot. Måste vara tom, annars spam (R7) |

**Sparad post**

| Fält | Typ | Beskrivning |
|------|-----|-------------|
| `referens` | text | `DP-` + 6 tecken i Crockford Base32, till exempel `DP-7K3M9Q`. Skapas slumpmässigt, unikt med villkorad skrivning |
| `skapad` | tidpunkt (UTC, ISO 8601) | |
| `kontakt` | objekt | `namn`, `epost`, `telefon`, `kundtyp` |
| `fakturering` | objekt eller saknas | Bara för företag: `foretagsnamn`, `organisationsnummer`, `fakturaadress`, `fakturareferens`, `faktura_epost`. Raderas med posten (FR-045) |
| `event` | objekt | `eventtyp`, `datum`, `starttid`, `timmar`, `postnummer`, `tillval`, `adress`, `antal_gaster`, `fritext` |
| `prisforslag` | objekt | Hela Prisförslaget, omräknat av servern (FR-014) |
| `mejl_dj` | status | `vantar` → `skickat` \| `misslyckat` |
| `mejl_besokare` | status | `vantar` → `skickat` \| `misslyckat`, eller `over_taket` från början när taket för bekräftelser var nått (revision 11, FR-059). `over_taket` skickas aldrig |
| `forsok` | heltal | Antal utskicksförsök |
| `radera_efter` | epoch-sekunder | Eventdatum + 12 månader, 00:00 Europe/Stockholm. DynamoDB TTL (FR-019) |

### 5a. Invarianter i aggregatet Bokningsforfragan

Aggregatet skapas bara via `Bokningsforfragan.ta_emot(...)`, och ett objekt som bryter mot en
invariant går inte att skapa (design by contract):

1. `kundtyp = foretag` ⇔ `fakturering` finns. En privatperson har aldrig faktureringsuppgifter.
2. `prisforslag` är räknat av Prissättning i samma anrop och har samma `prisversion` som de
   gällande reglerna. Ett belopp från klienten blir aldrig ett prisförslag.
3. `samtycke` är sant.
4. `radera_efter` = eventdatum + 12 månader, uträknat i aggregatet, aldrig angivet utifrån.
5. `mejl_dj` börjar som `vantar`. `mejl_besokare` börjar som `vantar`, eller som `over_taket`
   när taket för bekräftelser var nått när förfrågan togs emot (revision 11, FR-059).
6. Eventtyp, datum, starttid, timmar, postnummer och tillval är desamma i `event` och i den
   `Prisforfragan` som priset räknades från. Alla sex fälten i prisförfrågan jämförs, även de
   som inte påverkar priset, så att mejlen visar exakt det eventet som priset gäller.

### 5b. Domänhändelsen ForfraganMottagen

| Fält | Typ | Beskrivning |
|------|-----|-------------|
| `referens` | Referens | Förfrågan som har sparats |
| `tidpunkt` | tidpunkt (UTC) | När den sparades |

Händelsen innehåller inga personuppgifter. Utskick hämtar förfrågan via porten
`ForfraganRepository`.

**Tillstånd för ett mejlutskick**

```text
vantar ──(SES ok)──> skickat
   │
   └──(fel)──> vantar (omförsök, forsok + 1)
                  └──(sista försöket)──> misslyckat ──> SQS-kö för misslyckade ──> larm
```

En övergång till `skickat` görs med villkoret att statusen fortfarande är `vantar`. Därför
skickas inget mejl två gånger vid omförsök.

---

## 6. DynamoDB-tabell `djpiggvar`

En tabell, partitionsnyckel `pk`, ingen sorteringsnyckel. TTL-attribut `radera_efter`.
DynamoDB Streams med `NEW_IMAGE` och ett filter för `INSERT` där `pk` börjar med `FORFRAGAN#`.

| Post | `pk` | Övriga attribut | TTL |
|------|------|-----------------|-----|
| Förfrågan | `FORFRAGAN#DP-7K3M9Q` | Se 5 | Eventdatum + 12 månader |
| Dubblettnyckel | `DUBBLETT#<sha256>` | `referens`, `skapad` (revision 4, FR-056). Gäller bara om `skapad` är högst 10 minuter gammal, oavsett TTL. Skrivs i samma transaktion som förfrågan (research R5) | 10 minuter |
| Begränsning | `GRANS#<regel>#<sha256 av ip eller e-post>#<fönster>` | `antal` (atomisk ökning) | Fönstrets slut |

`<regel>` är till exempel `ip_timme`, `ip_dygn`, `epost_dygn` eller `pris_ip_timme`.
Taket för bekräftelser (revision 11, FR-059) är regeln `bekraftelser_dygn` med högst 30 per
dygn och samma avsändare, `alla`, för varje förfrågan. Den räknas bara när förfrågan sparas,
efter de andra reglerna och frågan om möjlig dubblett, precis före skrivningen. Ett försök som
ändå inte sparas, vid en samtidig dubblett eller ett tekniskt fel, kan räknas (research R51
punkt 6). Över taket stoppas inget: förfrågan
sparas med `mejl_besokare = over_taket`.
`<fönster>` är början på tidsfönstret, till exempel `2027-06-14T20`.

**Åtkomst per komponent (minsta behörighet)**

| Komponent | Rättigheter |
|-----------|-------------|
| API-Lambda | `PutItem`, `GetItem`, `UpdateItem` på tabellen |
| Mejl-Lambda | `GetItem` och `UpdateItem` på tabellen, läsa strömmen, `ses:SendEmail` och `ses:SendRawEmail` (SES v2 `SendEmail` med rått innehåll prövas mot `ses:SendRawEmail`) på identiteten `djpiggvar.se`, bara från företagets adress i `config/foretag.toml` (villkoret `ses:FromAddress`, T256, T261), `sqs:SendMessage` till kön för misslyckade |
| Trafikvakten (research R63) | `cloudwatch:GetMetricStatistics`, `cloudwatch:PutMetricData` i namnrymden `DjPiggvar/Trafik`, `cloudfront:GetDistribution` och `cloudfront:UpdateDistribution` på produktionens och testmiljöns distributioner, `sns:Publish` till larmämnet. Ingen åtkomst till tabellen |

---

## 7. Redaktionellt innehåll (revision 2)

Det redaktionella innehållet ligger i Sanity. Fält och valideringsregler finns i
[contracts/innehallsmodell.md](./contracts/innehallsmodell.md). Där finns de inte här också.
I bygget blir varje dokumenttyp en fryst dataclass i `src/djpiggvar/innehall/doman/modeller.py`.

| Entitet (spec) | Dokumenttyp | Antal | Relationer |
|----------------|-------------|-------|------------|
| Sida | `sida` | 6, fasta id | – |
| Sida (eventtyp) | `eventtyp` | 6, fasta id = eventtyperna i prisreglerna | Används av `dj` och `omdome` |
| – | `installningar` | 1 | – |
| – | `fraga` | 0–n | – |
| DJ-profil | `dj` | 0–n | `eventtyper` → `eventtyp` (0–n). Innehåller `mixar` |
| Mix | objekt i `dj` | 0–6 per DJ | – |
| Omdöme | `omdome` | 0–n | `eventtyp` → `eventtyp` (exakt 1) |
| Redigerare | medlem i Sanity-projektet | högst 20 (gratisplanen) | Hanteras i Sanity, inte i koden |

**Kontroller som går över flera källor** (gör bygget, inte Studio):
- Id:na för `eventtyp` i CMS:et och `eventtyper` i `config/prisregler.toml` måste vara samma.
  Saknas en eventtyp i CMS:et stoppas bygget.
- `dj.slug` får inte krocka med en fast sida.

**Livscykel för ett dokument**

```text
             spara                publicera                  bygget godkänt
(nytt) ──────────> utkast ───────────────────> publicerat ─────────────────> synligt på sajten
                     ▲                              │  │
                     └──────── ny ändring ──────────┘  └── bygget underkänt ──> föregående version
                                                                               ligger kvar, mejl
                                                                               till PUBLICERING_MOTTAGARE
avpublicera / ta bort (dj) ──> sidan tas bort vid nästa bygge ──> 301 till /om-oss/ (research R21)
```

**Härledd data i bygget**

| Data | Källa | Var |
|------|-------|-----|
| Bildvarianter (AVIF, WebP, 3 bredder) | Sanitys bild-API | `dist/bilder/`, cache i S3 (research R20) |
| Inbäddnings-URL för mix | `mix.url` | DJ-sidan, används först vid klick (research R22) |
| Omdirigeringar | Föregående sitemap jämfört med den nya | `omdirigeringar.json` och markeringar i sajtens bucket (research R21 och R63) |
| Prisavsnitt på sidorna och i `llms.txt` | `config/prisregler.toml` | Mallarna (FR-032) |

---

## 8. Företagsuppgifter (revision 2)

Fil: `config/foretag.toml`. Läses av bygget och av Lambdan (research R25).

| Fält | Typ | Regel |
|------|-----|-------|
| `bolagsnamn` | text | `"Zappiamo AB"` |
| `varumarke` | text | `"DJ Piggvar"` |
| `organisationsnummer` | text | `NNNNNN-NNNN`, rätt kontrollsiffra |
| `momsregistreringsnummer` | text | `SE` + organisationsnumrets siffror + `01` |
| `f_skatt` | sant/falskt | Godkänd för F-skatt |
| `postadress` | objekt | `gata`, `postnummer`, `ort` |
| `fakturaadress` | objekt eller saknas | Saknas = samma som postadressen |
| `epost` | text | boka@djpiggvar.se |
| `telefon` | text eller saknas | Visas bara om det finns. Saknas i den här versionen (ägarens beslut 2026-12-12) |
| `faktura_epost` | text | Obligatoriskt |
| `personuppgiftsbitraden` | lista av `{namn, syfte, land}` | AWS, Sanity. Visas på Integritet |

Alla fält utom `fakturaadress` och `telefon` är obligatoriska. Bygget och Lambdan startar inte om något saknas
(FR-044).
