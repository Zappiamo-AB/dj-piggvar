# R21. DJ-sidor, adresser och omdirigering

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Varje publicerad DJ får sidan `/dj/<slug>/`. Slug skapas i Studio från namnet och
får inte ändras efter publicering (en valideringsregel varnar). När en DJ avpubliceras eller tas
bort lägger bygget in `/dj/<slug>/ → /om-oss/` (301) i en **CloudFront KeyValueStore**. Den
CloudFront Function som redan skriver om URL:er läser den. Bygget jämför med föregående
driftsättnings sitemap (sparad i S3) för att hitta borttagna sidor.

**Motivering**: US4-7. KeyValueStore kan ändras utan att funktionen driftsätts om, och läsningar
ingår i funktionens pris.

**Alternativ som övervägdes**: En HTML-sida med meta refresh (ingen riktig 301, sämre för SEO),
omdirigeringar i S3 (fungerar bara med S3:s webbplatsläge, inte med OAC), att lägga in
omdirigeringarna i funktionens kod (kräver en CDK-driftsättning vid varje innehållsändring).
