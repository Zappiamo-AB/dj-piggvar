# R7. Skydd mot spam och missbruk

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**:
- **Honeypot**-fält som är dolt för människor (och hjälpmedel via `aria-hidden` och
  `tabindex="-1"`). Är det ifyllt svarar servern som vid lyckat inskick men sparar inget och
  skickar inget.
- **Begränsning per avsändare** i DynamoDB: högst 5 förfrågningar per IP-adress och timme,
  högst 20 per dygn, och högst 3 per e-postadress och dygn. Prisförslag: högst 120 per IP och
  timme. Överskridet ger HTTP 429 och en vänlig text.
- IP-adressen tas från headern `CloudFront-Viewer-Address`. Den skickas vidare via en origin
  request policy, eftersom API Gateway annars bara ser CloudFronts adress. Den sparas bara som
  SHA-256-hash och raderas med TTL efter högst 24 timmar.
- API Gatewayns gräns för hela API:t (till exempel 20 anrop/s, burst 40) skyddar mot
  kostnadsattacker.
- **API:t nås bara via CloudFront** (T177, ägarens beslut 2026-12-12). Annars kan den som
  anropar `execute-api`-adressen direkt skicka en egen `CloudFront-Viewer-Address` och
  komma runt gränsen per IP. CloudFront lägger till headern `x-djpiggvar-ursprung` med ett
  hemligt värde, och Lambdan svarar 403 om den saknas eller är fel, innan något räknas.
  Har Lambdan en tabell men ingen hemlighet är driften felkonfigurerad, och då avvisas alla
  anrop. Bara lokalt, utan både tabell och hemlighet, godtas anrop utan headern.
  Värdet ligger i SSM Parameter Store (`/djpiggvar/ursprungshemlighet`, standardparameter,
  gratis), skapas en gång med `scripts/skapa_ursprungshemlighet.sh` och läses av CloudFront
  och Lambdan vid driftsättningen. Det finns alltså inte i repot. Det är AWS dokumenterade
  sätt att begränsa en egen origin till CloudFront. Värdet byts genom att köra skriptet
  med `--byt` och driftsätta.
  - *Origin mTLS* (CloudFront sedan januari 2026, utan extra kostnad) är starkare, men kräver
    en egen CA vars nyckel blir en hemlighet, klientcertifikat i ACM us-east-1 som måste
    förnyas för hand, egen domän och truststore på API Gateway samt DNS-poster. Det tas
    senare, när bokningsförfrågan gör API:t mer värt att skydda (issue i inkorgen).
  - *Stänga av `execute-api`-adressen* räcker inte ensamt: HTTP API behöver då en egen domän,
    och den går lika gärna att anropa direkt.
  - *Lambda Function URL med OAC* (signerade anrop): se R3, formulär utan JavaScript kan
    inte skicka `x-amz-content-sha256`.
- **Svaret om en möjlig dubblett** (revision 4) visar referens och tid för en tidigare förfrågan
  för den som känner till e-postadressen och eventets uppgifter, och det räknas inte mot
  begränsningarna. Det är ett medvetet val: referensen ger inte åtkomst till något, och API
  Gatewayns gräns för hela API:t gäller fortfarande (förgranskningen av #80).
- **Om räknarna inte går att nå** (DynamoDB svarar inte eller stryper) stoppas anropet med
  HTTP 503 och ett allmänt fel. Det släpps inte igenom utan begränsning (ägarens beslut
  2026-12-12, granskningen av PR #31).

**Motivering**: Täcker FR-018 utan tjänster som kostar varje månad. AWS WAF kostar minst
cirka 6 USD per månad och spräcker budgeten på 50 kr.

*Ändrat 2027-01-01 (R63):* sajten flyttas till CloudFronts plan med fast pris, där WAF ingår.
Besökarens IP-adress kommer i headern `x-djpiggvar-besokare`, som en CloudFront Function skriver,
eftersom planen inte tillåter en egen origin request policy.

**Alternativ som övervägdes**: AWS WAF (kostnad), Cloudflare Turnstile eller reCAPTCHA (tredje
part, cookies och mer integritetstext), tidsfälla (kräver tid från servern, och sidan är statisk).
