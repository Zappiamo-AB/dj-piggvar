# R21. DJ-sidor, adresser och omdirigering

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Varje publicerad DJ får sidan `/dj/<slug>/`. Slug skapas i Studio från namnet och
får inte ändras efter publicering (en valideringsregel varnar). När en DJ avpubliceras eller tas
bort lägger bygget in `/dj/<slug>/ → /om-oss/` (301) i en **CloudFront KeyValueStore**. Den
CloudFront Function som redan skriver om URL:er läser den. Bygget jämför med föregående
driftsättnings sitemap (sparad i S3) för att hitta borttagna sidor.

**Ändring 2026-12-26 (ägarens beslut, PR A för US4, T113)**:

1. **Föregående sitemap hämtas över HTTP**, inte ur S3. `deploy.yml` hämtar redan den driftsatta
   sitemapen till `build/driftsatt-sitemap.xml` före synken, för IndexNow (R57 punkt 1).
   Omdirigeringarna jämförs mot samma fil, och hämtningen görs också för teststeget. Det blir
   ingen egen adapter för S3.
2. **Omdirigeringar läggs bara till.** Jämförelsen hittar bara slugar som försvann sedan
   föregående driftsättning, så en omdirigering i KeyValueStore tas inte bort vid nästa
   driftsättning. Den tas bara bort när en DJ publiceras igen med samma slug, eftersom sidan då
   finns igen.
3. **CI-rollen får rätten att skriva i KeyValueStore** redan i T113, begränsad till sajtens
   store. Resten av T116 är kvar i sin uppgift.

**Tillägg 2026-12-30 (T434, issue #243)**: Adressen till en avpublicerad DJ kan ge 404 en kort
stund innan den alltid ger 301, också i produktionen. Synken tar bort sidan innan
omdirigeringen skrivs, och därefter når den nya nyckeln troligen CloudFronts noder olika snabbt.
I nattkörningen 52721066631 handlade det om högst omkring en minut. Loggen visar inte vilken nod
som svarade, så den andra orsaken är en slutsats. Driftsättningen lämnas som den är, eftersom
glappet rättar sig självt och US4-7 inte har någon tidsgräns. Skrevs omdirigeringen före synken
skulle en misslyckad synk ge 301 för en sida som finns kvar.

**Ändring 2027-01-01 (R63, T447)**: KeyValueStore ersätts av en markering i bucketen, eftersom den
inte ingår i CloudFronts plan Free. Punkt 1 och 2 ovan gäller fortfarande. Punkt 3 och tillägget
2026-12-30 gäller tills T448 är driftsatt.

**Motivering**: US4-7. KeyValueStore kan ändras utan att funktionen driftsätts om, och läsningar
ingår i funktionens pris.

**Alternativ som övervägdes**: En HTML-sida med meta refresh (ingen riktig 301, sämre för SEO),
omdirigeringar i S3 (fungerar bara med S3:s webbplatsläge, inte med OAC), att lägga in
omdirigeringarna i funktionens kod (kräver en CDK-driftsättning vid varje innehållsändring).
