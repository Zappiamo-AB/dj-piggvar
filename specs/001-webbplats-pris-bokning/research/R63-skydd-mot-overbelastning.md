# R63. Skydd mot överbelastning och skenande kostnad (beslut 2027-01-01)

Del av [research för 001-webbplats-pris-bokning](../research.md). Gäller US7, FR-062, T445–T458 och
issue #241. Ändrar R3 (hosting), R7 (besökarens IP och kostnadsattacker), R16 (budgetlarmet) och
R21 (omdirigeringarna).

**Bakgrund** (kontrollerat i AWS-projektet 2027-01-01):

- Projektet är på AWS gratisplan till 2027-06-12, med 158,64 USD kvar i krediter. Planen ger inga
  räkningar, men när krediterna är slut stängs projektet.
- CloudFront betalas per användning. 10 miljoner anrop och 1 TB är gratis varje månad. Därefter
  kostar Europa 1,20 USD per miljon HTTPS-anrop och 0,085 USD per GB, utan tak.
- API:t har ett tak på 20 anrop i sekunden (R7). CloudFront har varken gräns eller larm.
- Budgeten `djpiggvar-manadsbudget` räknade av krediterna och visade 0 USD.
- Normal trafik de senaste 30 dagarna: cirka 18 000 anrop och 0,08 GB i produktionen, och högst
  5 204 anrop på en timme i båda distributionerna ihop.

**Beslut** (ägaren 2027-01-01):

1. **En trafikvakt** läser CloudFronts mätvärden var femte minut. Nivåerna gäller produktionen och
   testmiljön ihop, eftersom den fria nivån gäller hela projektet, och står i
   `config/trafikvakt.toml`:

   | | Anrop | Data |
   |---|---|---|
   | Larm, senaste timmen | 10 000 | 2 GB |
   | Stopp, senaste timmen | 50 000 | 20 GB |
   | Stopp, senaste dygnet | 300 000 | 30 GB |

   Nivån är nådd när värdet är lika med eller över gränsen, och 1 GB är 10⁹ byte. Dygnsgränserna
   motsvarar 9 miljoner anrop och 900 GB på 30 dagar, inom CloudFronts fria nivå. Enbart
   timgränsen hade släppt igenom cirka 36 miljoner anrop på en månad.
2. **Stoppet är automatiskt.** Vakten stänger av båda distributionerna (`Enabled: false`) och mejlar
   vilken gräns som nåddes och hur sajten öppnas. Ägaren öppnar den för hand. Nackdelen är godtagen:
   en angripare kan släcka sajten, och då går det inte heller att skicka en förfrågan.
3. **Budgeten räknas före krediterna**, så att den visar den verkliga förbrukningen.
4. **Utgiftsgränsen** i AWS Settings sätts till 20 USD, det lägsta beloppet, samma dag som projektet
   uppgraderas till betalplanen, före 2027-06-12. Den är taket för hela projektet, också för anrop
   direkt mot API:t, och pausar projektet när den nås.
5. **AWS WAF är en reserv som kopplas på för hand** under en attack (T454). Från 2027-02-01 kostar
   WAF bara för timmarna den är kopplad till distributionen, 0,01 USD i timmen, och 0,60 USD per
   miljon anrop. Gränsen är 1 000 anrop på 5 minuter per IP-adress.
6. **CloudFronts plan Free går inte att använda** (se nästa avsnitt). Ombyggnaden i PR A ligger kvar.

## Varför inte CloudFront Free

Det första beslutet i #241 var CloudFronts plan med fast pris, nivån Free. Ombyggnaden för den
driftsattes i PR A (#266) och PR B (#268). Före PR C visade det sig att projektets regler hindrar
planen:

- Ett konto på gratisplanen kan inte ha en plan med fast pris, och tjänsten som förvaltar planerna,
  `pricingplanmanager`, nekas i projektet (prövat 2027-01-01).
- Betalplanens regler (`PaidTierSCP` i AWS dokumentation) tillåter den inte heller. Det är inte
  prövat, eftersom uppgraderingen inte går att ångra.
- Vägen som återstår är *advanced features*. Den går inte att ångra, tar bort utgiftsgränsen och ger
  ägaren ansvaret för organisationen och inloggningarna.

Det som PR A byggde om fungerar med betalning per användning och ligger kvar. Det enda som blev sämre
är huvudena på 404-sidan. Öppnar AWS planen för projektets typ kan sajten flyttas utan en ny ombyggnad.

## Så fungerar vakten

- **Var**: en Lambda i `DriftStack`, i eu-north-1, som EventBridge startar var femte minut. Ett
  vanligt larm på CloudFronts mätvärden går inte: de finns bara i us-east-1, och projektets regler
  tillåter bara att mätvärden läses där, inte att larm eller SNS-ämnen skapas.
- **Kod**: kontexten `trafikvakt`, med hanteraren `djpiggvar.ingangar.lambda_trafikvakt.hantera`.
  Miljövariablerna är `DJPIGGVAR_DISTRIBUTIONER` (distributionernas id med komma emellan) och
  `DJPIGGVAR_LARMAMNE` (ämnets ARN).
- **Läsning**: `GetMetricStatistics` för `Requests` och `BytesDownloaded` i `AWS/CloudFront`, i
  us-east-1, med dimensionerna `DistributionId` och `Region=Global`.
- **Larmet**: vakten skriver `AnropPerTimme` och `BytesPerTimme` i namnrymden `DjPiggvar/Trafik` i
  eu-north-1, och vanliga larm där går till `djpiggvar-larm`. CloudWatch mejlar bara när larmet byter
  läge, så det blir inget nytt mejl var femte minut. Värdena skrivs före ett stopp, så att larmet går
  även om stoppet misslyckas.
- **Om vakten slutar fungera** går ett tredje larm: inget mätvärde på 30 minuter.
- **Stoppet**: mejlet skickas av vakten via samma ämne. En distribution som redan är avstängd rörs
  inte och ger inget nytt mejl. Går en inte att stänga prövas den andra ändå, och mejlet säger
  vilken som fortfarande är öppen. Mejlet skriver varje distribution med sajtens adress, det första
  namnet i distributionens `Aliases`, och distributionens id. Saknas `Aliases` används CloudFronts
  eget domännamn.
- **Efter att ägaren har öppnat sajten** räknas bara trafiken efter distributionens senaste ändring
  (`LastModifiedTime`). Annars hade dygnsgränsen stängt den igen direkt. Vakten behöver därför inget
  eget minne. Det gäller också `AnropPerTimme` och `BytesPerTimme`, så att larmet och stoppet räknar
  samma trafik.
- **En stängd sajt räknas inte alls.** Avstängningen tar några minuter att nå alla platser, så en
  stängd sajt får trafik också efter stoppet. Räknades den hade vakten kunnat stänga produktionen igen
  när ägaren bara har öppnat den och låter testmiljön vara stängd. Är båda stängda skriver vakten 0.
- **Nivåerna måste vara större än 0.** Annars är gränsen alltid nådd. Vakten startar inte med en
  sådan nivå, och larmet går efter 30 minuter (US7-10).
- **Kostnad**: Lambdan, schemat, de två egna mätvärdena och de tre larmen beräknas rymmas i de fria
  nivåerna. Det kontrolleras i T454.

### Behörigheter

Exekveringspolicyn får de åtgärder i EventBridge som CloudFormation behöver för schemat. Boundaryn
får `cloudwatch:GetMetricStatistics`, `cloudfront:GetDistribution` och
`cloudfront:UpdateDistribution`. Vaktens egen roll får ändra bara de två distributionerna. Den som
tar över vakten kan ändra dem, så rollen delas inte med någon annan Lambda.

## Det som Free saknar, och lösningen

| Saknas i Free | Används i dag till | Lösning |
|---|---|---|
| KeyValueStore | 301 för försvunna DJ-sidor (R21) | En markering i bucketen |
| Egna policyer för svarshuvuden | CSP, HSTS, `X-Frame-Options`, `noindex` i test | AWS färdiga policy, en funktion och API-Lambdan |
| Egna policyer för anrop till origin | `CloudFront-Viewer-Address` (R7) | En funktion skriver en egen header |
| Fler än en toppdomän per plan | `djpiggvar.zappiamo.se` | Adressen läggs ner (PR B) |

Avsnitten beskriver lösningarna som är i drift sedan PR A.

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
- API-Lambdan läser bara den headern. Under PR A lästes också `CloudFront-Viewer-Address`, eftersom
  API:t driftsätts före sajtstacken. Den togs bort i PR B (T451).

## Den gamla adressen (PR B)

En plan gäller en distribution med högst en toppdomän, så `djpiggvar.zappiamo.se` kunde inte ligga kvar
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

## Känd rest

- Mätvärdena släpar några minuter, och avstängningen tar några minuter att nå alla platser. En
  kraftig attack hinner alltså förbi gränsen innan sajten är stängd.
- Anrop direkt mot `execute-api` går förbi CloudFront och räknas inte. Där gäller API:ts tak på 20
  anrop i sekunden (R7), budgeten och utgiftsgränsen.
- En ändring av distributionen nollställer räkningen, även en driftsättning. En driftsättning som
  ändrar distributionen kan dessutom öppna en stängd sajt och ta bort en WAF som är kopplad för
  hand, eftersom CDK-koden säger att den är på och utan WAF.
- Går bara den ena distributionen att stänga räknas vid nästa kontroll bara trafiken till den andra.
  Mejlet säger att den är öppen. Når den själv en gräns för stopp försöker vakten igen vid varje
  kontroll och mejlar varje gång, tills den är stängd.
- Går den ena distributionen inte att läsa, eller mätvärdena inte att skriva, avbryts kontrollen utan
  stopp. Lambda försöker igen, och nästa kontroll kommer inom fem minuter. Fortsätter felet går larmet
  efter 30 minuter (US7-10).
- Går mejlet inte att skicka efter ett stopp skickas det inte igen, eftersom sajterna då är stängda.
  Larmet om mycket trafik går en egen väg och har då oftast redan mejlat.
- Det är inte prövat om vakten får stänga en distribution som har en WAF kopplad för hand. CloudFront
  kan kräva rättigheter i WAF för det. Nekas den mejlar vakten att sajten är öppen, och ägaren stänger
  den själv.
- Ett fel som API-Lambdan inte själv svarar på, till exempel ett avbrott i Lambdan eller API Gateways
  egna fel, har bara huvudena i AWS policy. Svaren är korta JSON-texter utan besökarens uppgifter.

**Alternativ som valdes bort**:

- *AWS WAF hela tiden*: från 2027-02-01 cirka 7,30 USD (73 kr) i månaden för produktionen plus
  0,60 USD per miljon anrop, även blockerade. Sajten hade varit uppe under en attack, men det
  spräcker SC-007.
- *CloudFronts nivåer Pro (15 USD) och Business (200 USD)*: samma hinder som Free, och de spräcker
  SC-007.
- *Bara larm, utan stopp*: en attack på natten hinner förbruka krediterna innan någon ser mejlet.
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
- [Projektets regler (SCP)](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html)
- [Activate advanced AWS features](https://docs.aws.amazon.com/accounts/latest/reference/activate-advanced-features.html)
- [Create a spend limit](https://docs.aws.amazon.com/accounts/latest/reference/create-spend-limit.html)
