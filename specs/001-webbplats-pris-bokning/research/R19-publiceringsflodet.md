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

**Ändring 2026-12-29** (T403, ägarens beslut): uppladdningen av testinnehållet skriver bara
dokument som har ändrats. Webhooken startar en körning per ändrat dokument, också när alla
skrivs i en transaktion, och `createOrReplace` räknas som en ändring fast innehållet är
detsamma. Skriptet körs av båda testfilerna i `tests/sanity`, och 2026-12-28 och 2026-12-29
avbröts ungefär 1 000 körningar av `publicera.yml`. Nu startar en uppladdning utan ändringar
ingen körning. Ändras flera dokument i testinnehållet startar fortfarande en körning per
dokument, vilket accepteras.

*Körningar som blir stående i kö:* 2026-12-29 väntade ett tiotal körningar 16–25 minuter utan
jobb, till exempel 52484166061, medan nyare körningar i samma grupp blev klara. GitHub ska bara
behålla den senaste väntande, så felet verkar ligga i GitHubs kö. De flesta skapades i skurarna
från uppladdningen, men att skurarna är orsaken är inte bevisat. Händer det igen utan en skur
behövs en ny undersökning.

*Alternativ som övervägdes:* ett filter i webhooken med `delta::changedAny` på ett märkfält.
Avböjdes, eftersom det kräver en ändring för hand i Sanity och ett fält som bara testerna
använder, och Sanity garanterar inte hur funktionen beter sig när ett dokument skapas.

**Ändring 2026-12-29** (ägarens beslut): `deploy.yml` och `publicera.yml` delar en kö per sajt, och
en publicering hämtar `main` när jobbet startar. Se R61.
