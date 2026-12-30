# R6. Mejlutskick, omförsök och larm

Del av [research för 001-webbplats-pris-bokning](../research.md).

*Ändras av R62 (2026-12-30):* avsändaren blir `boka@djpiggvar.se`, med en egen SES-identitet och
posterna i Route 53. Beslutet nedan gäller tills T430 är driftsatt.

**Beslut**: **Amazon SES** i eu-north-1 med domänidentiteten `zappiamo.se` (Easy DKIM) och en
egen MAIL FROM-domän `bounce.zappiamo.se`. Utskicket följer outbox-mönstret med
**DynamoDB Streams**:

1. API-Lambdan sparar förfrågan och svarar besökaren direkt (US2-6).
2. Strömmen (filter: bara `INSERT` av förfrågningar) startar mejl-Lambdan.
3. Mejl-Lambdan skickar mejlet till DJ Piggvar och bekräftelsen till besökaren och sparar status
   för vart och ett med villkorad uppdatering, så att ett omförsök aldrig skickar samma mejl två
   gånger. Undantaget är när SES har tagit emot mejlet men statusändringen inte blir av
   (strypning eller tidsgräns i DynamoDB): då skickar omförsöket mejlet igen. Utskicket skickar
   alltså minst en gång, och ett sådant dubbelutskick loggas (förgranskningen av #109).
4. Om utskicket misslyckas gör Lambda om det (upp till 10 gånger, max 6 timmar gammal post).
   Därefter hamnar posten i en SQS-kö för misslyckade utskick, och ett CloudWatch-larm på kön
   skickar e-post via SNS till ägaren. Det är strömmens on-failure-mål som lägger posten i kön,
   inte hanteraren. Hanteraren kastar därför ett fel så länge något mejl är `vantar` eller
   `misslyckat`, också när det sista försöket satte `misslyckat` (ägarens beslut 2026-12-15,
   #111).
5. Datumet bokningsvillkoren gäller från läser mejl-Lambdan ur `/bokningsvillkor.json` på
   webbplatsen (`contracts/sajt.md`). Går filen inte att läsa kastar hanteraren ett fel, och
   strömmen gör om försöket.

**Motivering**:
- Det finns ingen dubbelskrivning ("spara och lägg på kö"), som kan gå sönder halvvägs. Att
  posten sparas är det som startar utskicket, så ingen förfrågan går förlorad (FR-017).
- Lambdans läsningar från DynamoDB Streams är gratis.
- Reply-To i mejlet till DJ Piggvar sätts till besökarens adress (FR-015).
- En egen MAIL FROM-domän gör att SPF-posten för zappiamo.se inte behöver ändras.

**Engångssteg (manuella, dokumenteras i quickstart)**: DKIM-CNAME-poster och MX/SPF för
`bounce.zappiamo.se` hos GoDaddy, och att be AWS lyfta SES ur sandlådan (annars kan mejl bara
skickas till verifierade adresser).

**Google Workspace** (revision 2): zappiamo.se har sin e-post i Google Workspace. SES påverkar
inte den. SES-identiteten får egna DKIM-nycklar med egna selektorer, mottagning (MX) ändras inte,
och SPF för zappiamo.se rörs inte tack vare MAIL FROM-subdomänen. DMARC går igenom eftersom
DKIM-signaturen gäller `zappiamo.se`.

**Alternativ som övervägdes**: Spara och sedan skicka direkt i samma Lambda (förfrågan finns
kvar, men inget gör om utskicket), SQS mellan API och mejl (två skrivningar som kan gå isär),
EventBridge Pipes (fungerar men kostar och tillför en tjänst till).

*Gmail-API:t via Google Workspace* (revision 2) övervägdes och valdes bort:
- Att skicka i namnet på `djpiggvar@zappiamo.se` utan inloggning kräver ett tjänstekonto med
  domain-wide delegation. OAuth-scope begränsar vilka *data* kontot når men inte vilka
  *användare* det kan agera som. Ett tjänstekonto med `gmail.send` kan alltså skicka som vem som
  helst i domänen. Google rekommenderar att undvika domain-wide delegation när det går.
- Alternativet, en OAuth-token för en enda användare, är en långlivad hemlighet som slutar
  fungera om lösenordet byts eller åtkomsten återkallas.
- Det kräver ett Google Cloud-projekt och administratörssteg i Workspace, utöver AWS.
- Fördelarna är att ingen DNS behöver ändras och att skickade mejl syns i Skickat. De väger
  lättare än säkerhetsrisken och att allt annat ligger i AWS och i kod (constitution VII).
