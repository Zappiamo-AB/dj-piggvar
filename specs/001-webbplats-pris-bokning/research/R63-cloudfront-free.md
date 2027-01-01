# R63. Fast pris för CloudFront mot överbelastning (beslut 2027-01-01)

Del av [research för 001-webbplats-pris-bokning](../research.md). Gäller US7, FR-062, T445–T454 och
issue #241. Ändrar R3 (hosting), R7 (besökarens IP och kostnadsattacker), R16 (budgetlarmet) och
R21 (omdirigeringarna).

**Bakgrund** (kontrollerat i AWS-projektet 2027-01-01):

- Projektet är på AWS gratisplan till 2027-06-12, med 158,64 USD kvar i krediter. Planen ger inga
  räkningar, men när krediterna är slut stängs projektet.
- CloudFront betalas per användning. 10 miljoner anrop och 1 TB är gratis varje månad. Därefter
  kostar Europa 1,20 USD per miljon HTTPS-anrop och 0,085 USD per GB, utan tak.
- Budgeten `djpiggvar-manadsbudget` räknar av krediterna och visar 0 USD. Den larmar alltså i
  praktiken inte så länge det finns krediter.
- Normal trafik de senaste 30 dagarna: cirka 18 000 anrop och 0,08 GB i produktionen.

**Beslut** (ägaren 2027-01-01):

1. **CloudFronts plan med fast pris, nivån Free.** 0 USD i månaden utan överdragsavgifter, med WAF,
   DDoS-skydd, gräns per IP-adress och Route 53-zonen. Kvoten är 1 miljon anrop och 100 GB i
   månaden. Över den kan leveransen bli långsammare, men det kostar inget. AWS mejlar vid 50, 80
   och 100 %.
2. **AWS-projektet uppgraderas till betalplanen**, som planen kräver. Det går inte att ångra.
   Krediterna följer med. Ägaren uppgraderar själv, i PR C, när ombyggnaden är driftsatt.
3. **Ingen trafikvakt.** En Lambda som stänger sajten vid en attack övervägdes som ett mellansteg.
   Sajten har redan varit oskyddad i nästan två veckor, och några dagar till är en försumbar risk.
4. **Svagare huvuden på 404-sidan godtas** (se *Svarshuvudena*).
5. **Budgeten räknas före krediterna**, så att den visar den verkliga förbrukningen.
6. **En utgiftsgräns** i AWS Settings sätts vid uppgraderingen. Den är minst 20 USD och pausar hela
   projektet när den nås. Ägaren bestämmer beloppet då.

## Det som Free saknar, och lösningen

| Saknas i Free | Används i dag till | Lösning |
|---|---|---|
| KeyValueStore | 301 för försvunna DJ-sidor (R21) | En markering i bucketen |
| Egna policyer för svarshuvuden | CSP, HSTS, `X-Frame-Options`, `noindex` i test | AWS färdiga policy, en funktion och API-Lambdan |
| Egna policyer för anrop till origin | `CloudFront-Viewer-Address` (R7) | En funktion skriver en egen header |
| Fler än en toppdomän per plan | `djpiggvar.zappiamo.se` | Adressen läggs ner (PR B) |

Ombyggnaden fungerar också med dagens betalning per användning, så PR A och B driftsätts och prövas
före uppgraderingen.

### Omdirigeringarna

- En försvunnen DJ-sida ersätts av ett objekt på samma plats, `dj/<slug>/index.html`, med
  metadatat `omdirigering` satt till `/om-oss/`. S3 skickar det som `x-amz-meta-omdirigering`.
- En CloudFront Function på svaret (*viewer response*) gör om ett svar med den headern till 301
  och tar bort headern. Funktionen leder bara till adresser på sajten, som börjar med ett
  snedstreck som inte följs av `/` eller `\`.
- Listan över alla omdirigeringar ligger i `omdirigeringar.json` i bucketens rot, som ett JSON-objekt
  från sökväg till mål: `{"/dj/stig/": "/om-oss/"}`. Driftsättningen läser den och räknar ut ändringen
  som i dag (R21 punkt 2). Varje adress i listan får en markering.
- Listan är inte publik, eftersom den samlar namnen på alla DJ:ar som har tagits bort. Bucketens
  policy nekar CloudFront att läsa den, så adressen `/omdirigeringar.json` svarar 404.
- Ordningen: den nya listan sparas, synken hoppar över listan och alla omdirigerade sidor, därefter
  skrivs markeringarna, och sist invalideras cachen. Den gamla sidan ligger kvar tills markeringen
  har ersatt den, så den korta stunden med 404 (R21, tillägget 2026-12-30) försvinner. Misslyckas
  synken skrivs ingen markering. Avbryts driftsättningen efter att listan är sparad skriver nästa
  driftsättning de markeringar som saknas.
- Markeringen har `Cache-Control: no-cache`, som sidorna. Annars kan webbläsaren spara 301 också
  efter att DJ:n har publicerats igen.
- Går listan inte att läsa av något annat skäl än att den saknas avbryts driftsättningen före
  synken. Annars hade synken tagit bort markeringarna.

### Svarshuvudena

- Värdena står på ett ställe, `config/sakerhetshuvuden.toml`, som både `infra/` och API-Lambdan
  läser. Tabellen `[huvuden]` har headerns namn i små bokstäver och dess värde.
- Sidorna och filerna får dem av samma funktion på svaret som omdirigeringarna. I testmiljön lägger
  den också till `X-Robots-Tag: noindex`.
- API-Lambdan sätter dem själv på alla svar, också felen, eftersom funktionen inte körs när origin
  svarar 400 eller högre. Svaren till den som saknar JavaScript är HTML med besökarens uppgifter.
- API:ts svar i testmiljön får inte längre `X-Robots-Tag: noindex`, som den egna policyn satte förut.
  Svaren har `no-store`, de flesta är svar på POST, och testmiljöns `robots.txt` stänger ute
  sökmotorerna.
- Ett svar som en funktion ger direkt på anropet går till besökaren utan att svarsfunktionen körs.
  Det gäller 301 från `www.djpiggvar.se` och testmiljöns `robots.txt`, som inte visar någon sida.
- Alla beteenden har AWS policy `SecurityHeadersPolicy`. Den skriver inte över huvuden som redan
  finns, utom `nosniff`, som är samma värde.
- **Avvikelsen**: 404-sidan får bara AWS policy, alltså ingen CSP, `SAMEORIGIN` i stället för `DENY`
  och HSTS utan underdomäner. Sidan är statisk och har inga formulär.

### Besökarens IP-adress

- En funktion på anropet till `/api/*` skriver `x-djpiggvar-besokare` med `event.viewer.ip`. Den
  skriver alltid över ett värde som besökaren själv har skickat.
- AWS policy `AllViewerExceptHostHeader` skickar den vidare. Den skickar också besökarens övriga
  headers och cookies. API:t läser dem inte, och de loggas inte.
- API-Lambdan läser den nya headern först och annars `CloudFront-Viewer-Address`, eftersom API:t
  driftsätts före sajtstacken. Den gamla tas bort i PR B. Tills dess når ett värde som besökaren
  själv skickar i den gamla headern aldrig fram, eftersom den nya alltid finns.

## Den gamla adressen (PR B)

En plan gäller en distribution med högst en toppdomän, så `djpiggvar.zappiamo.se` kan inte ligga kvar
på produktionens distribution. Ägaren lägger ner adressen (2027-01-01): det finns inga kunder, Google
och Bing har den nya adressen, och den gamla är inte spridd. Länkar dit slutar fungera, också de i
bekräftelsemejl från före 2026-12-30.

Testmiljön ligger kvar på `test.djpiggvar.zappiamo.se`. Den har en egen distribution, ett eget
certifikat och egna poster hos GoDaddy, som inte får tas bort.

Ordningen:

1. Ett nytt certifikat för `djpiggvar.se` och `www.djpiggvar.se`. Det som används i dag har också den
   gamla adressen, och ACM förnyar bara ett certifikat när alla namnen kan valideras.
   Valideringsposterna för de två namnen finns redan i zonen. `scripts/skapa_certifikat.sh` jämför
   alla namnen, inte bara det första, så att det inte återanvänder det gamla.
2. Namnet och certifikatet byts i `infra/cdk.json` och driftsätts.
3. Ägaren tar bort CNAME-posten `djpiggvar` hos GoDaddy direkt efteråt, så att den inte pekar på en
   distribution som inte svarar på namnet, och valideringsposten `_699f….djpiggvar`.
4. De två certifikat som har den gamla adressen tas bort ur ACM.

## Planen (PR C)

- **WAF**: en web ACL per distribution, i us-east-1, skapad med ett skript som certifikatet (R3).
  Free har högst 5 regler. Gränsen per IP-adress räknas över 5 minuter. Förslaget är 1 000 anrop,
  och ägaren bestämmer den i PR C.
- **Planen**: resursen `AWS::PricingPlanManager::Subscription` i CloudFormation, om den finns i
  eu-north-1, annars AWS CLI. Free aktiveras direkt. Zonen för djpiggvar.se kopplas till
  produktionens plan.
- **Antal**: kontot får ha tre Free-planer. Två används, för produktionen och testmiljön.

## Känd rest

- Anrop direkt mot `execute-api` går förbi CloudFront och WAF. Där gäller API:ts tak på 20 anrop i
  sekunden (R7), budgeten och utgiftsgränsen.
- Ett fel som API-Lambdan inte själv svarar på, till exempel ett avbrott i Lambdan eller API Gateways
  egna fel, har bara huvudena i AWS policy. Svaren är korta JSON-texter utan besökarens uppgifter.
- Lambda, API Gateway och DynamoDB kostar fortfarande per användning.

**Alternativ som valdes bort**:

- *Nivån Pro (15 USD i månaden per distribution)*: har KeyValueStore men inte de egna policyerna.
- *Nivån Business (200 USD)*: har allt och hade sparat ombyggnaden, men spräcker SC-007.
- *AWS WAF med betalning per användning*: från 2027-02-01 cirka 7,30 USD i månaden per distribution
  plus 0,60 USD per miljon anrop, även blockerade. Det spräcker SC-007 och har inget tak.
- *Omdirigeringarna i funktionens kod*: högst 10 KB, och varje ändring av innehållet hade krävt att
  funktionen ändras utanför CDK.

## Källor

- [CloudFront flat-rate pricing plans](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html)
- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/)
- [CloudFront Functions event structure](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/functions-event-structure.html)
- [Managed response headers policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-response-headers-policies.html)
- [Managed origin request policies](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-origin-request-policies.html)
- [AWS::PricingPlanManager::Subscription](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-pricingplanmanager-subscription.html)
- [AWS Free Tier FAQs](https://aws.amazon.com/free/free-tier-faqs/)
- [AWS WAF pricing](https://aws.amazon.com/waf/pricing/)
- [Create a spend limit](https://docs.aws.amazon.com/accounts/latest/reference/create-spend-limit.html)
