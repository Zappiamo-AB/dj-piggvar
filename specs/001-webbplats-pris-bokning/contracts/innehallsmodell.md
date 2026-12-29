# Kontrakt: innehållsmodellen i CMS:et (Sanity)

Det här kontraktet gäller mellan redigerarna, Sanity Studio (`cms/schemas/`) och bygget
(`src/djpiggvar/innehall/`). Det täcker FR-026–FR-039, och besluten finns i
[research R18–R23](../research/R18-headless-cms.md).

- Studio *tillämpar* reglerna: ett dokument som bryter mot en regel med nivån **fel** kan inte
  publiceras.
- Bygget *kontrollerar* samma regler igen. Om innehåll ändå är fel stoppas driftsättningen
  (FR-029). Det täcker till exempel innehåll som har ändrats via API:t.

## Gemensamt

**Språkfält.** All text som visas på sajten är ett objekt `{sv, en}`. Svenska är obligatoriskt
(nivå **fel**). Engelska är valfritt och visas inte förrän engelska publiceras (FR-024).

**Bild.** En Sanity-bild med `alt: {sv, en}`. Svensk alternativtext är obligatorisk (FR-030).
Bilden måste vara minst 1 200 px bred, annars ges en **varning**. Den regeln gäller inte kundernas
logotyper, som har egna regler under `fakta`. SVG går inte att använda i något bildfält
(**fel** i Studio och i bygget, ägarens beslut 2026-12-29, research R20).

**Social länk.**

| Fält | Typ | Regel |
|------|-----|-------|
| `tjanst` | lista | `instagram`, `facebook`, `tiktok`, `youtube`, `soundcloud`, `mixcloud`, `spotify`, `annan` |
| `url` | URL | `https`. Värden ska matcha tjänsten utom för `annan` (**fel**) |

Adressen matchar tjänsten när värdnamnet är tjänstens domän eller en underdomän till den: `instagram.com`, `facebook.com`, `tiktok.com`, `youtube.com` eller `youtu.be`, `soundcloud.com`, `mixcloud.com` och `spotify.com` (till exempel `open.spotify.com`). För `annan` räcker `https` och ett värdnamn. En okänd tjänst är fel. Kontrollen gäller också verksamhetens länkar i `installningar` (PR #209, agentgranskningen).

**Blanksteg runt texten.** Blanksteg och radbrytningar först och sist i ett textfält tas bort när
innehållet läses in, oavsett källa (Sanity eller ögonblicksbilden). Längden prövas på texten utan
dem, och det är den texten som publiceras (T374).

**Begränsad rik text.** Lagras i Sanity som Portable Text per språk, `{sv: [block], en: [block]}`,
med stycken, fetstil (`strong`), länkar (`link` med `href`) och punktlistor. En sektion i `sektioner`
har formen `{_key, _type: "sektion", rubrik, text: {sv: [block]}, bild?}`. Bygget gör om blocken till
HTML (`p`, `strong`, `a`, `ul`, `li`). Länkar får gå till sajten (adresser som börjar med `/`, men inte `//`), till `https://`
och till `mailto:`. Studio och bygget följer samma regel (**fel**). Sektionernas text är också
begränsad rik text och visas med fetstil, länkar och punktlistor (ägarens beslut 2026-12-27). I
ögonblicksbilden är en sektions text `stycken: [{sv: <html>}]`, som de andra rika texterna.
Sektionens bild är valfri och visas i 16:9 under sektionens text, med redaktörens beskärning och
hotspot (T384, ägarens beslut 2026-12-29). I ögonblicksbilden är den `bild: {fil, alt}`, som
sidans bild. Slug är `{_type: "slug", current}`, en referens `{_ref}` och en
bild `{asset: {_ref}, alt}`.

**Enskilda dokument.** `installningar`, `bokningsvillkor` och `fakta` finns i ett exemplar, med
typens namn som id. Dokument med fasta id står under respektive typ.

Begränsningar för texterna nedan anges i tecken.

## Dokumenttyper

### `installningar` (ett enda dokument)

| Fält | Typ | Regel |
|------|-----|-------|
| `sociala_lankar` | lista av social länk | Verksamhetens länkar (FR-036) |

Företagsuppgifter, kontaktuppgifter och faktureringsuppgifter ligger inte i CMS:et utan i
`config/foretag.toml` (research R25, FR-044).

### `sida` (ett dokument per fast sida)

Id:t är fast: `start`, `pris-och-boka`, `utrustning` (revision 16), `om-oss`, `vanliga-fragor`, `kontakt`,
`integritet`.
Sidorna kan inte skapas eller tas bort i Studio, bara redigeras. Adresserna styrs av koden.
För `pris-och-boka` används än så länge bara `uppdaterad`, till dateringen (FR-052). Sidans texter
kommer från `content/sv/ui.toml`, eftersom API:t renderar samma mall utan CMS (research R54 punkt 7).

| Fält | Typ | Regel |
|------|-----|-------|
| `titel` | språkfält | 1–60 (**fel**) |
| `beskrivning` | språkfält | 50–155 (**fel**). Används som meta-beskrivning |
| `rubrik` | språkfält | 1–80 (**fel**). Sidans `<h1>` |
| `ingress` | språkfält | Högst 300 |
| `bild` | bild | Valfritt. På Start visas den i full bredd bakom rubriken, tonad med token `overlay`. Liggande foto från en riktig spelning, minst 2 400 px brett |
| `sektioner` | lista av `{rubrik, text, bild?}` | Texten är begränsad rik text: stycken, fetstil, länkar och punktlistor. Inga rubriker inne i texten och inga inbäddningar |

Priser skrivs aldrig som belopp i texten. Prisavsnitten på Start, Pris och boka och Vanliga frågor
genereras av mallarna från prisreglerna (FR-032). Behöver en text nämna ett pris, svarstiden
eller F-skatten används platshållarna under `fraga` nedan. De får stå i alla textfält på alla
sidor: `titel`, `beskrivning`, `rubrik`, `ingress` och sektionernas `rubrik` och `text`, och
likaså i `eventtyp` och `omrade`, som har samma fält plus `kort_text` och `lokalt` (T340, ägarens
beslut 2026-12-22: all redaktionell text som nämner pris, svarstid eller F-skatt).
Studio visar en **varning** om texten innehåller ett belopp ("kr" efter en siffra).

### `eventtyp` (sex dokument)

Id:t är fast och samma som i prisreglerna: `brollop`, `foretagsfest`, `fodelsedag`, `student`,
`klubb`, `privatfest`. Adresserna är fasta enligt [sajt.md](./sajt.md).

Fälten är desamma som för `sida`, plus `kort_text` (språkfält, högst 160), som används i listor
och i `llms.txt`.

### `fraga` (vanliga frågor)

| Fält | Typ | Regel |
|------|-----|-------|
| `fraga` | språkfält | 1–150 (**fel**) |
| `svar` | språkfält, begränsad rik text | Obligatoriskt (**fel**) |
| `amne` | lista | Ett av ämnena i FR-047: `ingar`, `uppsattning`, `speltid`, `musik`, `formote`, `framforhallning`, `svarstid`, `betalning`, `avbokning`, `reserv`, `resor`, `onskelatar`, `ljus_och_ljud`, `publiken`, `forfragan`, `ovrigt` (**fel** om det saknas) |
| `omraden`, `eventtyper` | referenser | Valfritt. Frågan visas också på de sidorna |
| `ordning` | heltal | Obligatoriskt (**fel**). Sorteringsordning (T405) |

Priser skrivs som platshållare, till exempel `{pris:grundpaket}`, `{pris:extra_timme}` och
`{pris:tillval.toppar}`, och grundpaketets timmar som `{pris:timmar}`. Mallen fyller i dem
från prisreglerna (research R26). Ett tillval utan pris ger texten `pris.pa_forfragan_i_text` i
`content/sv/ui.toml` ("pris på förfrågan", med liten bokstav eftersom den står mitt i en mening), så att svaret visar beloppet när tillvalet får ett pris. Okända
platshållare, och tillval som inte finns i prisreglerna, ger **fel**.

Svarstiden och F-skatten skrivs inte heller som fri text, utan som platshållare (T339, ägarens
beslut 2026-12-22):

- `{kontakt:svarstid}` ger svarstiden, till exempel "1–3 dagar", från nyckeln
  `kontakt.svarstid` i `content/sv/ui.toml`, som bara har intervallet. Meningarna om svarstiden i prisräknaren
  (`forfragan.svarstid`) och i mejlet (`mejl.svarstid`) byggs av samma nyckel, så att svarstiden
  står på ett enda ställe.
- `{foretag:f_skatt}` ger meningen "DJ Piggvar drivs av Zappiamo AB, som är godkänt för
  F-skatt.", med varumärket och bolagsnamnet från `config/foretag.toml` och meningen från
  `foretag.f_skatt` i `content/sv/ui.toml` (ägarens beslut 2026-12-22). Är `f_skatt` falskt och platshållaren används ger det **fel**, så
  att sajten aldrig påstår något som inte stämmer.

Platshållare får stå i frågan (`fraga`) och svaret (`svar`), i textfälten i `sida`,
`eventtyp` och `omrade` (se `sida` ovan) och i tillvalstexternas `beskrivning` (`tillval_text`).
Längdgränserna gäller texten efter ifyllningen, alltså den som visas och står i
meta-beskrivningen. Blir en text för lång när platshållarna fylls i ger det **fel**, och felet
nämner platshållarna i texten. Allt som har formen `{<sort>:<namn>}` med en annan sort än de tre,
till exempel `{pirs:grundpaket}`, ger **fel** som en okänd platshållare. I bildernas
alternativtext (`alt`) får platshållare inte stå: en platshållare där ger **fel**, och
alternativtextens längd prövas som förut (agentgranskningen av #175). Alla tre sorterna, `{pris:…}`, `{kontakt:…}` och `{foretag:…}`, har samma form,
`{<sort>:<namn>}` med gemener och utan mellanslag. Står något som liknar en platshållare kvar
efter ifyllningen, till exempel `{pris :grundpaket}`, `{pris.grundpaket}` eller `{Pris:timmar}`,
ger det **fel**, så att ingen platshållare publiceras som rå text (T340).

### `dj` (FR-034, FR-035)

| Fält | Typ | Regel |
|------|-----|-------|
| `namn` | text | 1–47 (**fel**), eftersom DJ-sidans titel är `<namn> \| DJ Piggvar` och får ha högst 60 tecken (`contracts/sajt.md`). Unikt bland DJ:arna (**fel**), utan skillnad på gemener och versaler och utan blanksteg först och sist (T412) |
| `slug` | slug från namnet | Unik, `[a-z0-9-]`. **Varning** om den ändras efter publicering (R21) |
| `foto` | bild | Valfritt. Utan foto visas vinylplatshållaren |
| `kort_presentation` | språkfält | 1–155 (**fel**). Används på Om oss och som meta-beskrivning, som har högst 155 tecken (`contracts/sajt.md`, T370) |
| `presentation` | språkfält, begränsad rik text | Obligatoriskt (**fel**). CV: erfarenhet, typer av event |
| `eventtyper` | lista av referenser till `eventtyp` | Valfritt |
| `genrer` | lista av text | Högst 10, högst 30 tecken var |
| `spelar_sedan` | årtal | Valfritt, 1970–innevarande år. Visas som "DJ sedan 2009" (FR-034) |
| `sociala_lankar` | lista av social länk | Valfritt |
| `mixar` | lista av mix | Högst 6 |
| `ordning` | heltal | Obligatoriskt (**fel**). Ordning på Om oss (T405) |
| `uppdaterad` | datum | `_updatedAt` i Sanity, `uppdaterad` i ögonblicksbilden. DJ-sidans "Senast uppdaterad", `dateModified` och `<lastmod>` (FR-052) |

Fält för pris, tillgänglighet eller bokning av en enskild DJ finns inte (FR-035).

**Mix** (FR-037)

| Fält | Typ | Regel |
|------|-----|-------|
| `titel` | text | 1–100 (**fel**) |
| `url` | URL | Värden `soundcloud.com`, `mixcloud.com` eller `open.spotify.com` (**fel**) |

Tjänsten bestäms av värden. Spelaren laddas först vid klick ([sajt.md](./sajt.md#musik-på-dj-sidorna)).

### `omdome` (FR-039)

| Fält | Typ | Regel |
|------|-----|-------|
| `text` | språkfält | 1–600 (**fel**) |
| `namn` | text | 1–60 (**fel**). Som kunden har godkänt, till exempel "Anna och Erik" |
| `eventtyp` | referens till `eventtyp` | Obligatoriskt (**fel**) |
| `datum` | datum | Obligatoriskt (**fel**) och inte i framtiden |
| `kalla` | lista | `google`, `facebook`, `mejl`, `annan`. Obligatoriskt (**fel**) |
| `lank` | URL | Valfritt. Visas som "Läs på Google" och så vidare |
| `samtycke` | sant/falskt | Måste vara sant (**fel**): "Kunden har godkänt att omdömet visas" |
| `omrade` | referens till `omrade` | Valfritt. Omdömet visas också på områdessidan |

### `omrade` (två dokument, FR-046)

Id:t är fast: `linkoping-och-ostergotland` och `goteborgsregionen` (research R54 punkt 10, som
ersätter de fyra id:na `linkoping`, `norrkoping`, `ostergotland` och `goteborgsregionen`). Varje id kopplas i
koden till en zon i prisreglerna och till en adress enligt [sajt.md](./sajt.md).

Fälten är desamma som för `sida`, plus `lokalt` (språkfält, begränsad rik text), som till
exempel tar upp lokaler där DJ Piggvar har spelat. Bygget kräver minst 250 ord egen text per sida.

### `tillval_text` (ett per tillval i prisreglerna, och ett för grundpaketet, FR-050)

| Fält | Typ | Regel |
|------|-----|-------|
| `tillval_id` | lista, id från prisreglerna | Unikt (**fel**). Bygget stoppas om ett tillval i prisreglerna saknar text. Grundpaketet har id:t `grundpaket` |
| `beskrivning` | språkfält | 1–300 (**fel**) |
| `foto` | bild | Valfritt |
| `uppdaterad` | datum | `_updatedAt` i Sanity, `uppdaterad` i ögonblicksbilden. Utrustning och Pris och boka dateras också efter tillvalstexterna de visar: "Senast uppdaterad", `dateModified` och `<lastmod>` (FR-052, T355) |

Priset skrivs aldrig som belopp här. Platshållarna under `fraga` får stå i `beskrivning`.

### `bokningsvillkor` (ett enda dokument, FR-048)

| Fält | Typ | Regel |
|------|-----|-------|
| `text` | språkfält, begränsad rik text | Obligatoriskt (**fel**) |
| `galler_fran` | datum | Obligatoriskt (**fel**). Visas på sidan och i bekräftelsemejlet (via `/bokningsvillkor.json`, `contracts/sajt.md`) |

### `fakta` (ett enda dokument, FR-051)

| Fält | Typ | Regel |
|------|-----|-------|
| `siffror` | lista av `{varde, etikett}` | Till exempel `{varde: "120", etikett: "bröllop sedan 2015"}`. Båda fälten är obligatoriska (**fel**). Högst 4 (**fel**) |
| `kunder` | lista av `{namn, logotyp, tillstand}` | `namn` och `logotyp` är obligatoriska (**fel**). `tillstand` måste vara sant (**fel**): "Kunden har godkänt att logotypen visas" |
| `uppdaterad` | datum | `_updatedAt` i Sanity, `uppdaterad` i ögonblicksbilden. Start och Om oss dateras också efter faktan när de visar den (FR-052, T355) |

Studio visar texten "Ange bara verkliga uppgifter" vid fälten.

**Logotypen** är en PNG eller WebP, så att genomskinligheten finns kvar. Andra format, till exempel
JPEG och SVG, ger **fel** i Studio och i bygget. En logotyp lägre än 96 px ger en **varning**,
eftersom den visas 32 px hög, också på skärmar med tredubbel upplösning. Sajten har mörk bakgrund,
så Studios hjälptext vid fältet säger att kunden ska lämna en version för mörk bakgrund (T388,
ägarens beslut 2026-12-29).

## Vad bygget hämtar

En GROQ-fråga per dokumenttyp, bara publicerade dokument (utan `drafts.`-prefix), via
`https://<projekt>.api.sanity.io/v<datum>/data/query/production`, alltså API:t direkt och inte
CDN:et `apicdn`, så att ett bygge som webhooken startar direkt efter en publicering inte får ett
gammalt svar ur CDN:ets cache (research R19, ändring 2026-12-28). Svaret görs om till
frysta dataclasses i `src/djpiggvar/innehall/doman/modeller.py`. Fält som saknas eller är fel ger ett
byggfel med dokumentets namn och fältets svenska etikett, så att felmejlet (research R19) går
att förstå för en redigerare.

Felet börjar med dokumentets namn, som `Sidan 'start'`, `Eventtypen 'brollop'`, `Området 'goteborgsregionen'`,
`DJ:n 'DJ Stig'`, `Tillvalstexten 'rokmaskin'`, `Frågan med ordning 3`, `Kunden 'Exempel AB'` eller
`Fakta`, till exempel `DJ:n 'DJ Stig': Presentation saknas.` (T379). En kund utan namn anges med sin
plats i listan, `Kund nummer 2: Namn saknas.` (T352).

En DJ utan namn anges med sin slug, som Studio visar under namnet, och inte med en plats i listan,
eftersom Sanity inte lämnar DJ:arna i samma ordning som Studio visar dem (T404):

- `DJ:n med slug 'stig': Namn saknas.`
- `En DJ utan namn och slug: Namn saknas.`

Ett namn eller en slug med bara blanksteg saknas också. Felet om SVG börjar på samma sätt:
`DJ:n med slug 'stig': Foto får inte vara SVG. Använd JPEG, PNG eller WebP.`

Ett för långt namn, eller samma namn som en annan DJ, stoppar bygget (T412). `DJ Ture` och `dj ture`
är samma namn. Har två DJ:ar både samma namn och samma slug gäller felet namnet:

- `DJ:n 'dj ture': Namnet finns redan hos en annan DJ.`

Studio visar vid fältet Namn:

- `Namnet finns redan hos en annan DJ. Välj ett annat namn.`
- `Högst 47 tecken, nu 48.`

En DJ eller en fråga utan ordning stoppar bygget (T405). Frågan anges då med sin text, eftersom
ordningen saknas. Ordningen 0 är giltig:

- `DJ:n 'DJ Stig': Ordning saknas.`
- `Frågan 'Vad ingår i priset?': Ordning saknas.`
- `En fråga utan text och ordning: Ordning saknas.`

En tillvalstext utan id anges med början av sin beskrivning, högst 40 tecken, som Studio visar under
namnet (T407). Ett id med bara blanksteg saknas också:

- `Tillvalstexten som börjar 'Två toppar på stativ': Tillvalets id saknas.`
- `En tillvalstext utan id och beskrivning: Tillvalets id saknas.`

## Det som aldrig finns i CMS:et

Prisregler, zoner och moms (FR-032), företagsuppgifter (FR-044), bokningsförfrågningar och andra uppgifter om besökare
(FR-033), systemtexter som knappar, fel och mejl (FR-024), samt adresser till fasta sidor.
