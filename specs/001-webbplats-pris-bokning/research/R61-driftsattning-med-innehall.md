# R61. Driftsättningen bygger från Sanity, med reserv (beslut 2026-12-29)

Del av [research för 001-webbplats-pris-bokning](../research.md). Gäller T382, T409 och T410.

**Bakgrund**: `deploy.yml` bygger från ögonblicksbilden, så en kodändring skulle skriva över det
som redigerarna har publicerat. `deploy.yml` och `publicera.yml` kan också synka till samma bucket
samtidigt. Ägaren vill att en brådskande rättelse, till exempel av ett säkerhetshål, alltid når ut,
också när innehållet i Sanity är trasigt.

**Beslut** (ägaren 2026-12-29):

1. **Källan.** Teststeget bygger från testprojektet (`SANITY_PROJEKT_ID_TEST`) och produktionen från
   produktionsprojektet (`SANITY_PROJEKT_ID_PRODUKTION`). Så länge en variabel saknas byggs det
   steget från ögonblicksbilden, som förut, så att PR:en kan mergas före T118.
2. **Reserven i tre steg.** Det senaste innehållet fungerar när bygget, sajttesterna och Lighthouse
   går igenom, samma kontroller som i `publicera.yml` (FR-029). Annars skulle nästa kodändring få ut
   innehåll som publiceringen har stoppat. Reserven har redan klarat Lighthouse en gång och prövas
   bara med bygget och sajttesterna, så att prestanda aldrig stoppar en brådskande rättelse.
   Driftsättningen provar i ordning:
   1. `sanity`: det senaste innehållet från Sanity.
   2. `reserv`: det senast fungerande innehållet, när det första inte fungerar eller Sanity inte
      svarar. Hela kodändringen når ut, och bara den senaste innehållsändringen saknas.
   3. `ingen`: inte heller reserven fungerar, eller så finns ingen. Servern (CDK-stackarna)
      driftsätts, men sajten synkas inte och omdirigeringarna och IndexNow körs inte.
3. **Besked.** I `reserv` och `ingen` får mottagarna ett felmejl med innehållsfelet och vilken
   reserv som användes. I `ingen` blir körningen dessutom röd, men först i ett eget jobb sist, så
   att ett trasigt testinnehåll inte hindrar produktionen. Röktesterna mot teststeget stoppar
   fortfarande produktionen.
4. **Reservens form.** Svaren från Sanity sparas som de kom, i en fil (`build/sanity-svaret.json`),
   och inte i ögonblicksbildens form. Då går reserven genom samma kod som ett vanligt bygge, och
   den nya kodens tolkning gäller. Bilderna hämtas som vanligt från bildcachen eller Sanity.
   Bygget rensar bilder som innehållet inte använder ur bildcachen, så cachen läggs undan före
   försöket med det senaste innehållet och återställs före reserven. Annars kan en bild som är
   borttagen i Sanity saknas när reserven byggs.
5. **Lagringen.** En egen privat bucket i `DriftStack`, med nyckeln `<miljö>/sanity-svaret.json`.
   Bara driftsättningsrollen får läsa och skriva där. Filen skrivs över efter varje lyckad synk som
   byggdes från Sanity, i `deploy.yml` och `publicera.yml`. Bucketen har ingen versionshantering,
   så en borttagen DJ försvinner ur reserven vid nästa publicering. Rollen läser bucketens namn ur
   stackens utdata. Saknas bucketen eller filen fortsätter driftsättningen utan reserv.
6. **En kö per sajt.** Jobben som skriver till en sajt delar gruppen `sajten-test` eller
   `sajten-produktion` på jobbnivå, med `queue: max`, så att ett väntande jobb inte avbryts av ett
   nytt. Arbetsflödenas egna grupper är kvar på arbetsflödesnivå: en väntande driftsättning ersätts
   bara av en nyare, och många publiceringar i rad slås ihop till den senaste.
7. **Två jobb i `deploy.yml`**, `test` och `produktion`. Med ett jobb skulle en publicering i
   produktionen vänta på hela driftsättningen och kunna ta omkring 12 minuter (gränsen är 10,
   FR-028). Med två köer är uppskattningen 7–8 minuter: Lighthouse förlänger varje jobb med omkring
   2 minuter (mätt 2026-12-29 i `publicera.yml`: 28 s för Chromium och 87 s för sidorna). Väntar
   publiceringen både på en pågående publicering och en driftsättning kan den ta omkring 10 minuter.
8. **Publiceringen hämtar `main` när jobbet startar**, inte commiten från när den beställdes. Annars
   kan en publicering som har väntat på en driftsättning lägga tillbaka den äldre koden.
   Publiceras något medan `main` driftsätts kan sidorna få den nya koden några minuter före servern,
   eller fast röktesterna mot teststeget fallerar. Så var det redan, eftersom webhooken startar från
   `main`, och det accepteras.
9. **En vanlig publicering är oförändrad**: fungerar innehållet inte ligger föregående version kvar
   (US4-5).

**Regel för kontraktet med Sanity**: ett nytt fält är valfritt i koden tills innehållet är ifyllt i
produktionen, och görs obligatoriskt i en senare PR. Annars hamnar driftsättningen i `ingen`, och
gamla sidor möter en ny server.

**Motivering**: GitHub avbryter annars den som väntar när en ny körning ställs i samma grupp.
`queue: max` låter upp till 100 vänta och går inte att kombinera med `cancel-in-progress: true`.
Grupper delas mellan arbetsflöden. GitHub garanterar inte ordningen i kön
([dokumentationen](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency)).

**Alternativ som övervägdes**:
- *Stoppa hela driftsättningen vid ett innehållsfel*: en säkerhetsrättelse får vänta på en text.
- *Bara servern vid ett innehållsfel*: ett säkerhetshål i sidorna eller deras JavaScript är kvar.
- *Publicera det trasiga innehållet ändå*: en DJ utan slug har ingen adress att få en sida på.
- *Ögonblicksbilden i repot som reserv*: den är testinnehåll och får aldrig ersätta riktigt innehåll.
- *Reserven i `actions/cache` eller en artefakt*: båda försvinner efter en tid utan användning.
- *Reserven i sajtens bucket*: den synkas med `--delete` och nås utifrån via CloudFront.
