# R63. Skydd mot överbelastning och skenande kostnad (beslut 2027-01-01)

Del av [research för 001-webbplats-pris-bokning](../research.md). Gäller US7, FR-062, T445–T451 och
issue #241. Ändrar R7 (skyddet mot kostnadsattacker) och R16 (budgetlarmet).

**Bakgrund** (kontrollerat i AWS-projektet 2027-01-01):

- Projektet är på AWS gratisplan till 2027-06-12, med 158,64 USD kvar i krediter. Planen ger inga
  räkningar, men när krediterna är slut stängs projektet.
- CloudFront betalas per användning. 10 miljoner anrop och 1 TB är gratis varje månad. Därefter
  kostar Europa 1,20 USD per miljon HTTPS-anrop och 0,085 USD per GB, utan tak.
- API:t har ett tak på 20 anrop i sekunden (R7). CloudFront har varken gräns eller larm.
- Budgeten `djpiggvar-manadsbudget` räknar av krediterna och visar 0 USD. Den larmar alltså i
  praktiken inte så länge det finns krediter.
- Normal trafik de senaste 30 dagarna: högst 5 204 anrop på en timme, båda distributionerna ihop.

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
3. **AWS WAF med betalning per användning väljs bort.** Från 2027-02-01 kostar det cirka
   7,30 USD i månaden per distribution plus 0,60 USD per miljon anrop, även blockerade. Det
   spräcker SC-007.
4. **CloudFronts plan med fast pris, nivån Free, tas senare** (T451), tillsammans med
   uppgraderingen till betalplanen före maj 2027. Konton på gratisplanen kan inte använda den.
5. **Budgeten räknas före krediterna**, så att den visar den verkliga förbrukningen.

## Så fungerar vakten

- **Var**: en Lambda i `DriftStack`, i eu-north-1, som EventBridge startar var femte minut. Ett
  vanligt larm på CloudFronts mätvärden går inte: de finns bara i us-east-1, och projektets regler
  tillåter bara att mätvärden läses där, inte att larm eller SNS-ämnen skapas.
- **Kod**: kontexten `trafikvakt`, med hanteraren `djpiggvar.ingangar.lambda_trafikvakt.hantera`.
  Miljövariablerna är `DJPIGGVAR_DISTRIBUTIONER` (distributionernas id med komma emellan) och
  `DJPIGGVAR_LARMAMNE` (ämnets ARN).
- **Läsning**: `GetMetricStatistics` för `Requests` och `BytesDownloaded` i `AWS/CloudFront`, med
  dimensionerna `DistributionId` och `Region=Global`.
- **Larmet**: vakten skriver `AnropPerTimme` och `BytesPerTimme` i namnrymden `DjPiggvar/Trafik`, och
  vanliga larm i eu-north-1 går till `djpiggvar-larm`. CloudWatch mejlar bara när larmet byter läge,
  så det blir inget nytt mejl var femte minut. Värdena skrivs före ett stopp, så att larmet går
  även om stoppet misslyckas.
- **Om vakten slutar fungera** går ett tredje larm: inget mätvärde på 30 minuter.
- **Stoppet**: mejlet skickas av vakten via samma ämne. En distribution som redan är avstängd rörs
  inte och ger inget nytt mejl. Går en inte att stänga prövas den andra ändå, och mejlet säger
  vilken som fortfarande är öppen.
- **Efter att ägaren har öppnat sajten** räknas bara trafiken efter distributionens senaste ändring
  (`LastModifiedTime`). Annars hade dygnsgränsen stängt den igen direkt. Vakten behöver därför inget
  eget minne.
- **Kostnad**: Lambdan, schemat, de två egna mätvärdena och de tre larmen beräknas rymmas i de fria
  nivåerna. Det kontrolleras i T450.

## Behörigheter

Exekveringspolicyn får de åtgärder i EventBridge som CloudFormation behöver för schemat. Boundaryn
får `cloudwatch:GetMetricStatistics`, `cloudfront:GetDistribution` och
`cloudfront:UpdateDistribution`. Vaktens egen roll begränsas till de två distributionerna. Den som
tar över vakten kan ändra dem, så rollen delas inte med någon annan Lambda.

## Känd rest

- Mätvärdena släpar några minuter, och avstängningen tar några minuter att nå alla platser. En
  kraftig attack hinner alltså förbi gränsen innan sajten är stängd.
- Anrop direkt mot `execute-api` går förbi CloudFront och räknas inte. Där gäller API:ts tak, och
  budgeten larmar.
- En ändring av distributionen nollställer räkningen, även en driftsättning. En driftsättning som
  ändrar distributionen kan dessutom öppna en stängd sajt, eftersom CDK-koden säger att den är på.

## CloudFront Free (T451)

0 USD i månaden utan överdragsavgifter, med WAF, DDoS-skydd, gräns per IP-adress och Route 53-zonen.
Riktvärdet är 1 miljon anrop och 100 GB i månaden. Det här måste lösas i samma skiva:

| Hinder | Väg framåt |
|---|---|
| KeyValueStore saknas i Free (R21) | Omdirigeringarna i funktionens kod |
| Egna policyer för anrop till origin saknas (`CloudFront-Viewer-Address`, R7) | En CloudFront Function skriver besökarens IP i en egen header |
| Egna policyer för svarshuvuden saknas | AWS färdiga policy och en funktion för CSP. Funktionen körs inte när origin svarar 400 eller högre, så 404-sidan behöver en egen lösning |
| En toppdomän per plan | `djpiggvar.zappiamo.se` får troligen en egen distribution. Kontot får ha tre Free-planer |

Samtidigt sätts en utgiftsgräns i AWS Settings. Den kräver betalplanen, är minst 20 USD och pausar
hela projektet när den nås.

**Alternativ som valdes bort**:
- *Bara larm, utan stopp*: en attack på natten hinner förbruka krediterna innan någon ser mejlet.
- *Uppgradera till betalplanen nu*: då försvinner gratisplanens garanti mot räkningar innan skyddet
  är ombyggt.

## Källor

- [CloudFront flat-rate pricing plans](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html)
- [CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/)
- [AWS WAF pricing](https://aws.amazon.com/waf/pricing/)
- [Create a spend limit](https://docs.aws.amazon.com/accounts/latest/reference/create-spend-limit.html)
- [Projektets regler (SCP)](https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html)
