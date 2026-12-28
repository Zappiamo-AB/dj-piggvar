# R19. Publiceringsflödet: från CMS till sajt (FR-028, FR-029)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**:

1. En redigerare publicerar i Studio.
2. En **Sanity-webhook** (filter: publicerade dokument) anropar GitHub API:t
   `POST /repos/Zappiamo-AB/dj-piggvar/actions/workflows/publicera.yml/dispatches` med
   `{"ref": "main"}`. Tokenen är en finkornig GitHub-token som bara får starta arbetsflöden i
   det här repot (`Actions: write`). Den ligger i webhookens header-inställning i Sanity och
   förnyas en gång per år.
3. Arbetsflödet `publicera.yml` hämtar innehållet, bygger `dist/`, kör sajttesterna och
   Lighthouse på en sida per sidtyp, och driftsätter (S3-synk och CloudFront-invalidering).
4. GitHub Actions `concurrency: publicera` utan `cancel-in-progress`: en körning åt gången, och
   bara den senaste väntande körningen behålls. Den hämtar det senaste innehållet, så ingen
   publicering försvinner (kantfallet "många publiceringar i snabb följd").
   *Ändring 2026-12-27 (förgranskningen av #216, ägarens beslut):* en grupp per miljö,
   `publicera-test` och `publicera-produktion`. Med en gemensam grupp kunde testprojektets
   webhooks ersätta en väntande publicering i produktionen, som då syntes först efter
   nattkörningen.
5. Om en kontroll fallerar driftsätts inget och föregående version ligger kvar. Arbetsflödet
   skickar ett mejl via SES till adresserna i GitHub-variabeln `PUBLICERING_MOTTAGARE` (som
   standard djpiggvar@zappiamo.se), med vilken sida och vilket fält som är fel, på svenska.
6. Ett schemalagt körning varje natt fångar en webhook som inte gick fram.

Beräknad tid från publicering till synlig ändring: cirka 4–6 minuter (hämtning och bygge under
1 min, tester 1 min, Lighthouse 2–3 min, driftsättning 1 min). Kravet är 10 minuter.

**Motivering**: Inget körs hela tiden. Kodändringar och innehållsändringar går genom samma
bygge och samma kontroller (constitution, Arbetsflöde). Token kan bara starta arbetsflöden, inte
ändra kod.

**Alternativ som övervägdes**:
- *Webhook till en egen Lambda som startar bygget*: ännu en komponent och ändå en GitHub-token.
- *Schemalagd kontroll var 5:e minut*: ingen hemlighet i Sanity, men GitHub kan försena
  schemalagda körningar med flera minuter, vilket hotar 10-minuterskravet.
- *`repository_dispatch`*: kräver `Contents: write`, alltså rätt att ändra koden.
- *Bygge i AWS CodeBuild*: fungerar, men ger två CI-system.

**Ändring 2026-12-28** (ägarens beslut, PR #218): bygget frågar Sanitys API direkt
(`<projekt>.api.sanity.io`) i stället för CDN:et `apicdn.sanity.io`. Webhooken startar bygget
direkt efter en publicering, och CDN:et kan då svara med en lista ur sin cache där ändringen
saknas, så att den inte syns förrän nästa publicering (US4-1). Integrationstesterna i
`sanity.yml` fallerade två gånger i rad av det skälet efter att T158:s uppladdning hade startat ett
40-tal körningar av `publicera.yml` som ställde samma fråga. Datasetet är publikt, så API:t
kräver ingen token, och ett bygge ställer bara en fråga per dokumenttyp. Sanity rekommenderar
API:t utan CDN för bygg som startas av en webhook.
