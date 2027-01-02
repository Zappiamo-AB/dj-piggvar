# R62. Domänen djpiggvar.se (beslut 2026-12-30)

Del av [research för 001-webbplats-pris-bokning](../research.md). Gäller US6, T420–T433 och issue
#211. Ändrar R4 och R6, som gäller för `zappiamo.se` tills varje steg nedan är driftsatt.

**Bakgrund**: Ägaren köpte djpiggvar.se 2026-12-26. Sajten och mejlen använder underdomäner till
zappiamo.se, vars DNS sköts för hand hos GoDaddy.

**Beslut** (ägaren 2026-12-26, 2026-12-27 och 2026-12-30):

1. **Adressen.** `https://djpiggvar.se` är sajtens enda adress. `www.djpiggvar.se` och
   `djpiggvar.zappiamo.se` svarar med 301 dit. Testmiljön ligger kvar på
   `test.djpiggvar.zappiamo.se`, eftersom en flytt inte ger besökarna något.
2. **Zonen** ligger i Route 53 och sköts i `infra/`. Domänen är kvar hos Loopia, där
   namnservrarna byts en gång. Toppdomänen måste peka på CloudFront med en ALIAS-post, och det
   har Loopia inte. Zonen får en egen stack, `DjPiggvarDoman`, och tas inte bort med stacken.
   `DriftStack` beror redan på sajtstackarna, så zonen kan inte ligga där utan en cykel när
   sajten behöver den. Sajtstacken läser zonens id ur `infra/cdk.json` och importerar det inte från
   `DjPiggvarDoman`. Annars går ändringar av sajtens namn inte att backa, eftersom CloudFormation
   nekar en stack att ta bort en export som används.
3. **DNSSEC är av efter flytten.** Loopia signerar zonen i dag, och `.se` har en DS-post. Den
   måste vara borta, och ha hunnit löpa ut ur cacharna, innan namnservrarna byts. Annars
   underkänner många resolvrar svaren från Route 53, och domänen slutar fungera där. Signering i
   Route 53 kräver en KMS-nyckel (ungefär 1 USD i månaden), och ett fel med nyckeln kan ta ner
   hela domänen. Priset för beslutet är sämre skydd mot förfalskade DNS-svar.
4. **Mejladressen** är `boka@djpiggvar.se`, för avsändaren, Reply-To i bekräftelsen, DJ Piggvars
   mejl och kontaktuppgifterna på sajten. djpiggvar.se blir ett domänalias i Google Workspace,
   och gruppen djpiggvar får aliaset `boka`. Ett gruppalias följer med till ett domänalias
   (`docs/drift.md` §8, prövat med `faktura` 2026-12-30), så ingen ny grupp behövs.
   Samma grupp tar emot larmen och svar på äldre mejl, som i dag. `ekonomi@zappiamo.se`
   ändras inte. Larmen, budgetlarmet och publiceringens felmejl (`PUBLICERING_MOTTAGARE`) går
   fortfarande till `djpiggvar@zappiamo.se` (ägaren 2026-12-31).
5. **SES.** djpiggvar.se får en egen identitet med Easy DKIM och MAIL FROM `bounce.djpiggvar.se`,
   med posterna i zonen. Identiteten för zappiamo.se är kvar tills den nya avsändaren är prövad
   i produktion. Den ligger kvar i `DriftStack` under en egen nyckel i `infra/cdk.json`,
   `gammal_ses_doman`, och `ses_doman` styr bara vem som får skicka (ägaren 2026-12-31). Domänen
   på en identitet går inte att ändra: `cdk diff` visar att CloudFormation ersätter identiteten,
   och djpiggvar.se finns redan i `DjPiggvarDoman`.
   *Ändrat 2026-12-31 (T436):* den nya avsändaren är prövad i produktion (T431, T435), och ägaren
   har beslutat att identiteten för zappiamo.se tas bort. Ingen roll i kontot får skicka via den.
   Dess fem poster hos GoDaddy tas bort efter driftsättningen. Den som vill skicka från
   zappiamo.se igen skapar en ny identitet, med nya DKIM-poster.
6. **SPF och DMARC** för djpiggvar.se är som för zappiamo.se: SPF släpper igenom Google
   Workspace, och DMARC är `p=none` med rapporter till `dmarc@zappiamo.com`. Eftersom rapporterna
   går till en annan domän måste zappiamo.com godkänna det med en TXT-post hos GoDaddy.
   Svaren som skickas från Gmail signerar Google med en egen DKIM-nyckel, `google._domainkey` i
   zonen, bredvid nycklarna för SES (punkt 5).
7. **Certifikatet.** En distribution har ett certifikat, så ett nytt med alla tre namnen skapas
   i us-east-1 med `scripts/skapa_certifikat.sh`. Det gamla är kvar tills det nya används.
   CloudFront nekar ett certifikat som inte är utfärdat, och ACM kan behöva flera timmar efter att
   valideringsposterna finns. Posterna driftsätts därför före namnen, i en egen PR (ägaren
   2026-12-30). En begäran som inte har validerats inom 72 timmar går ut.
8. **`/api/*` omdirigeras inte.** En webbläsare får göra om ett POST till ett GET vid 301, och då
   försvinner förfrågan från en sida som var öppen vid bytet. Sidorna anropar API:t med relativa
   adresser, så det fungerar på alla tre namnen.
9. **Bara de två gamla namnen omdirigeras**, inte varje okänt namn. Röktesterna och teststeget
   använder CloudFronts egen adress. Filerna under `/css/`, `/js/`, `/fonts/` och `/bilder/`
   omdirigeras inte heller (ägaren 2026-12-30, efter förgranskningen av #253). API:t svarar med
   HTML till den som inte har JavaScript, och den sidan hämtar sina filer från namnet den visas
   på. Säkerhetspolicyn `default-src 'self'` blockerar en fil som leds till ett annat namn, så
   sidan hade visats utan stil.
10. **301 får en kort cachetid**, en timme, så att bytet går att backa. Den förlängs inte förrän
    adressen har fungerat ett tag.
11. **Skyddet mot DDoS (issue #241) kommer senare.** #211 behåller dagens uppsättning av
    CloudFront, med alla namnen på samma distribution. Skyddet tas i #241 före uppgraderingen
    till betalplanen, senast i maj 2027 (ägaren 2026-12-30).

*Ändrat 2027-01-01 (T451, issue #241):* ägaren lägger ner `djpiggvar.zappiamo.se`. Punkt 1, 7, 8 och
9 gäller därefter bara `www.djpiggvar.se`, och certifikatet har två namn. Skälen och ordningen står
i [R63](./R63-skydd-mot-overbelastning.md), *Den gamla adressen*.

## Ordningen

Varje steg är en PR som driftsätts och prövas innan nästa mergas.

| Steg | PR | Efteråt |
|------|----|---------|
| A | Zonen, posterna för mejl och SES-identiteten. Sedan stängs DNSSEC av och namnservrarna byts | Mejl till `boka@djpiggvar.se` kommer fram. Sajten och mejlen är oförändrade |
| B1 | Certifikatet och dess valideringsposter i zonen. Får mergas före T423 | Certifikatet är utfärdat, när namnservrarna är bytta. Sajten och mejlen är oförändrade |
| B2 | Namnen och certifikatet på distributionen, och ALIAS-posterna i sajtstacken | Sajten svarar på alla namnen, med den gamla adressen som kanonisk |
| C | Basadressen, 301, IndexNow. Sedan Search Console, Bing och CORS i Sanity | `djpiggvar.se` är sajtens adress |
| D | Avsändaren och mottagaren i `config/foretag.toml` och rätten i SES | Mejlen skickas från `boka@djpiggvar.se` |
| E | Avsändarens namn skickas till SES (T435) | Mejlen visar `DJ Piggvar` och `DJ Piggvar webbplats` |
| F | SES-identiteten för zappiamo.se tas bort (T436) | Ägaren tar bort dess fem poster hos GoDaddy |

B2 och C är två steg, så att 301 aldrig pekar på ett namn som ännu inte svarar. D kommer efter A,
eftersom svaren på mejlen annars studsar, och när SES har godkänt DKIM för djpiggvar.se. Mellan bytet av namnservrar och steg B2 visar
djpiggvar.se ingen sida. Där ligger bara Loopias parkeringssida i dag.

## CORS i Sanity (steg C)

| Projekt | Med inloggningsuppgifter | Utan |
|---------|--------------------------|------|
| Produktion | `https://djpiggvar.sanity.studio`, `http://localhost:3333` | `https://djpiggvar.se` |
| Test | `https://djpiggvar-test.sanity.studio`, `http://localhost:3333` | `https://test.djpiggvar.zappiamo.se` |

**Kostnad**: zonen kostar 0,50 USD i månaden plus en liten avgift för uppslag. Uppslag av
ALIAS-poster mot CloudFront är gratis. SC-007 (50 kr i månaden) hålls.

**Alternativ som övervägdes**:
- *Zonen kvar hos Loopia*: ingen ALIAS-post, och CloudFronts fasta adresser är en betald tjänst.
- *djpiggvar.se omdirigerar till den gamla adressen*: ger inte en egen adress i sökresultaten.
- *`djpiggvar@djpiggvar.se`*: fungerar utan ett nytt alias, men `boka@` säger vad adressen är till för.
- *Hela bytet i en PR*: 301 kan peka på ett namn vars DNS-svar ännu saknas i cacharna, och ett
  fel i mejlen eller sajten blir svårare att backa.
