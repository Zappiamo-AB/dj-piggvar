# Drift av DJ Piggvar

Engångssteg och rutiner som inte kan göras i kod (constitution VII). Stegen följer
`specs/001-webbplats-pris-bokning/quickstart.md` §8. Bocka av och skriv datum när ett steg är gjort.

## 1. AWS-projektet och CDK (T015)

- [x] AWS-projekt i AWS nya kontoupplevelse, gratisplanen, region eu-north-1, CLI-profil
      `zappiamo` (`aws login --profile zappiamo`), konto 830393773877.
- [x] CDK-bootstrap i eu-north-1:
      `npx aws-cdk@2 bootstrap aws://830393773877/eu-north-1` (2026-12-12).
- [x] Snävare exekveringspolicy (T310, research R53, klar 2026-12-22). Stegen görs i den här ordningen:
      1. Före merge av PR:en för T310 (gjort 2026-12-22): `AWS_PROFILE=zappiamo scripts/skapa_exekveringspolicy.sh`.
         Skriptet skapar boundaryn `djpiggvar-cdk-grans` och policyn `djpiggvar-cdk-exekvering`
         ur `infra/policyer/`, eller gör filernas innehåll till en ny förvald version. Ingen av
         dem används förrän i nästa steg, men boundaryn måste finnas innan rollerna får den.
      2. Merge. Driftsättningen lägger boundaryn på appens roller, medan exekveringsrollen har
         sina gamla rättigheter.
      3. Bootstrap om med policyn (gjort 2026-12-22, i konsolen). Kommandot som skriptet skriver ut,
         `npx --no-install cdk bootstrap aws://830393773877/eu-north-1 --cloudformation-execution-policies arn:aws:iam::830393773877:policy/djpiggvar-cdk-exekvering`,
         fallerade med inloggningen från `aws login`: CloudFormation fick *"The security token
         included in the request is invalid"* när exekveringsrollen skulle ändras, och stacken
         rullades tillbaka. Gör det i stället i CloudFormation-konsolen: stacken CDKToolkit →
         *Update stack* → *Make a direct update* → *Use existing template*, sätt parametern
         `CloudFormationExecutionPolicies` till policyns ARN och ändra inget annat. Under
         *Permissions* väljs *Use existing role*, som behåller stackens läge i dag: ingen
         tjänsteroll. Välj inte *Change IAM role* och ingen roll i listan. Rutan under
         *Capabilities* (IAM-resurser med egna namn) kryssas i.
      4. Pröva med en driftsättning som ändrar en roll eller en resurs (`workflow_dispatch` på
         *Driftsätt* efter en liten ändring). Fallerar den på en saknad rättighet: lägg till
         den i `infra/policyer/exekvering.json` i en PR och kör steg 1 igen, eller bootstrap om
         utan `--cloudformation-execution-policies` (i konsolen: töm parametern) för att få tillbaka
         de gamla rättigheterna. Prövat 2026-12-22 med en driftsättning som uppdaterade
         Lambdafunktionerna. Ändringar av roller är prövade av driftsättningarna 2026-12-29
         (#232, en ny roll) och 2026-12-31 (#257, ändrade policyer), utan saknade rättigheter
         (issue #183).

      En ny tjänst i en stack kräver en ändring i `exekvering.json` (testerna i
      `tests/infra/test_exekveringspolicy.py` säger till) och att steg 1 körs före merge.

### Projektets regler (SCP)

Reglerna förvaltas av AWS och kan inte ändras utan att aktivera "advanced features", vilket inte
går att ångra. De nekar CloudFormation utanför eu-north-1, men tillåter ACM, Budgets, CloudFront
och IAM i us-east-1 (docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html).
Därför ligger alla stackar i eu-north-1, och certifikatet och budgeten skapas med AWS CLI.

## 2. Certifikat, budget och domän (T015)

- [x] Certifikatet för CloudFront i us-east-1:
      `DOMANER=djpiggvar.zappiamo.se AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh`.
      ARN: `arn:aws:acm:us-east-1:830393773877:certificate/01ccb8c3-807b-4204-b36f-21a329137d51`
      (begärt 2026-12-12).
- [x] Lägg in valideringsposten hos GoDaddy för zappiamo.se (typ CNAME), 2026-12-12. Skriptet visar namn och
      värde. Namnet skrivs utan `.zappiamo.se` eftersom GoDaddy lägger till domänen:
      `_699f72ebe22d3a169b73ba880392c10c.djpiggvar` →
      `_4d68871b916f45f5ae140ec1a5726814.wzccmgtwzk.acm-validations.aws.`
- [x] Certifikatet utfärdat (ISSUED) 2026-12-12 och inskrivet under `certifikat_arn` i
      `infra/cdk.json`. ACM förnyar det automatiskt så länge valideringsposten finns kvar hos
      GoDaddy. *Används inte längre:* certifikatet och posten tas bort i T451 (sist i avsnittet).
- [x] Budgetlarm 5 USD per månad: `AWS_PROFILE=zappiamo scripts/skapa_budget.sh` (2026-12-12).
- [x] Samma kommando igen, så att budgeten räknar förbrukningen före krediterna (T450, research
      R63, 2027-01-01). Skriptet uppdaterar budgeten som finns. Mejladressen och gränserna ändras inte.
- [x] Driftsätt (första gången manuellt 2026-12-12, från grenen 001-fas1-fas2-sparljus):
      `scripts/paketera_lambda.sh` och sedan
      `cd infra && AWS_PROFILE=zappiamo npx --no-install cdk deploy --all --app "uv run python app.py"`.
      CDK-klienten är sedan T313 ett utvecklingsberoende med exakt version i `package.json`,
      låst i `package-lock.json`. Kör `npm ci` först: med `--no-install` hämtar `npx` den
      aldrig från registret (research R46 punkt 2). Första gången kördes `npx aws-cdk@2`.
      Utan `certifikat_arn` får sajten CloudFronts egen adress (`dxxxx.cloudfront.net`), som går
      att testa direkt. Bygget av sajten kräver att `config/foretag.toml` är ifylld (T098).
- [x] Lägg in CNAME `djpiggvar` → `delkodtg3ccwo.cloudfront.net` (2026-12-12) (stackens utdata
      `DistributionDoman`) hos GoDaddy och kontrollera att https://djpiggvar.zappiamo.se svarar.

- [x] Lägg ner `djpiggvar.zappiamo.se` (T451, research R63, *Den gamla adressen*, 2027-01-01), i den
      här ordningen:
      1. Begär ett certifikat för `djpiggvar.se` och `www.djpiggvar.se`:
         `AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh`. Posterna i zonen validerar det redan.
         Skriv in ARN:en under `certifikat_arn` i `infra/cdk.json` när det är `ISSUED`.
         Begärt och utfärdat 2027-01-01: `arn:aws:acm:us-east-1:830393773877:certificate/c737b807-fc13-442c-9833-489b0b477c13`.
      2. Merga. Kontrollera `https://djpiggvar.se` och att `https://www.djpiggvar.se` leder dit.
      3. Ägaren tar bort två CNAME-poster hos GoDaddy: `djpiggvar` och
         `_699f72ebe22d3a169b73ba880392c10c.djpiggvar`. Posterna med `test.djpiggvar` i namnet är
         testmiljöns och ska vara kvar.
      4. Ta bort de två certifikat som har den gamla adressen ur ACM i us-east-1: `01ccb8c3-…` och
         `ace43e21-…`.
      5. Uppdatera boundaryn i AWS, så att rättigheterna till KeyValueStore försvinner också där:
         `AWS_PROFILE=zappiamo scripts/skapa_exekveringspolicy.sh`. Driftsättningen gör det inte.

      Backa före steg 3 genom att återställa PR:en. Därefter måste posterna först läggas in igen.
- [x] Certifikatet för djpiggvar.se, www.djpiggvar.se och djpiggvar.zappiamo.se (T433, research
      R62 punkt 7): `AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh`. ARN:
      `arn:aws:acm:us-east-1:830393773877:certificate/ace43e21-3c9b-4f42-a6cf-3e159c7709c5`
      (begärt och utfärdat 2026-12-30). De två namnen under djpiggvar.se valideras av posterna i zonen
      (`certifikatvalidering` i `infra/cdk.json`), och djpiggvar.zappiamo.se av posten som redan
      finns hos GoDaddy. *Ersatt 2027-01-01 (T451):* certifikatet är borttaget. Posterna i zonen
      validerar det nya och ska vara kvar.
      ACM ser posterna i zonen först när bytet av namnservrar (§11 steg 7) syns i DNS.
      Kör skriptet igen för att se läget. Certifikatet måste vara `ISSUED` innan det skrivs in
      under `certifikat_arn` (T425). Har det inte validerats inom 72 timmar går begäran ut. Då
      begär skriptet ett nytt med en annan ARN. Kontrollera då att posterna är desamma.
      Det gamla certifikatet tas inte bort.
- [x] Sajten på alla tre namnen (T425, 2026-12-30): `domaner` och `certifikat_arn` i `infra/cdk.json`.
      ALIAS-posterna för djpiggvar.se och www.djpiggvar.se skapas av `DjPiggvarSite`. Merga inte
      förrän certifikatet är `ISSUED` (annars rullas sajtstacken tillbaka) och mejl till
      `boka@djpiggvar.se` kommer fram (§11). SES behöver inte ha godkänt DKIM. Kontrollera efter
      driftsättningen att `uv run pytest tests/smoke --base-url https://djpiggvar.se` går igenom.
      Fram till T427 gällde det också de två andra namnen, som sedan dess svarar med 301.
      Backa genom att återställa PR:en: då används det gamla certifikatet och bara det gamla namnet.
      Det går eftersom zonens id står i `infra/cdk.json` (`zon_id`) och inte importeras från
      `DjPiggvarDoman`. Skapas zonen om får den ett nytt id, som då skrivs in där.
- [x] `https://djpiggvar.se` är sajtens adress, och de två andra namnen leder dit med 301
      (T427, research R62, 2026-12-30). Det första namnet under `domaner` i `infra/cdk.json` är adressen och måste vara
      samma som `BAS_URL` i `src/djpiggvar/ingangar/sokvagar.py`. Kontrollera efter driftsättningen:
      1. `uv run pytest tests/smoke --base-url https://djpiggvar.se` går igenom. Det prövar också
         301, `/api/prisforslag` och stilmallen på de gamla namnen
         (`tests/smoke/test_gamla_namnen.py`).
      2. Loggen från *Ge sökmotorerna besked med IndexNow* har varje sida på djpiggvar.se en gång.
         Alla räknas som nya, eftersom adressen är ny.
      3. Loggen från *Räkna ut omdirigeringarna* säger 0 nya.

      Backa genom att återställa PR:en. Webbläsare kan ha sparat 301 i upp till en timme.

- [x] Hemligheten för headern från CloudFront till API:t (2026-12-12) (T177, research R7), **innan** stackarna
      med T177 driftsätts. Annars går driftsättningen från `main` inte igenom:
      `AWS_PROFILE=zappiamo scripts/skapa_ursprungshemlighet.sh`. Värdet ligger i SSM
      (`/djpiggvar/ursprungshemlighet`, eu-north-1) och aldrig i repot. Byt värdet med `--byt`
      och driftsätt. Under de minuter det tar för CloudFront att få det nya värdet svarar API:t
      403, så byt när det är lugnt.

- [x] Certifikatet för testmiljön (T149, research R29), ett eget certifikat för
      `test.djpiggvar.zappiamo.se`. ACM kan inte lägga till namn i ett befintligt certifikat, och ett
      nytt gemensamt certifikat hade krävt att produktionens distribution bytte certifikat:
      `DOMANER=test.djpiggvar.zappiamo.se AWS_PROFILE=zappiamo scripts/skapa_certifikat.sh`.
      ARN: `arn:aws:acm:us-east-1:830393773877:certificate/9abda8bd-58b0-4b7e-8a62-4a6ef80325ab`
      (begärt 2026-12-13).
- [x] Lägg in valideringsposten hos GoDaddy för zappiamo.se (typ CNAME), 2026-12-13:
      `_0b0e1aae683e84297374cab79ee98012.test.djpiggvar` →
      `_686d362c764e406316e00fe666cdafea.wzccmgtwzk.acm-validations.aws.`
      Ta inte bort den, då förnyas certifikatet inte.
- [x] Certifikatet utfärdat (ISSUED) 2026-12-13 och inskrivet under `test_certifikat_arn` i
      `infra/cdk.json`.
- [x] Lägg in CNAME `test.djpiggvar` → `d26c0iu9nei36s.cloudfront.net`
      (utdata `DistributionDoman` från `DjPiggvarTestSite`, inlagd 2026-12-13) hos GoDaddy och
      kontrollera att https://test.djpiggvar.zappiamo.se svarar.

Testmiljön (T148, T150, research R29): stackarna `DjPiggvarTestApi` och `DjPiggvarTestSite` med
tabellen `djpiggvar-test`. Den skickar `X-Robots-Tag: noindex` och svarar på `/robots.txt` med
`Disallow: /`. `deploy.yml` driftsätter först teststeget och `DjPiggvarDrift`, synkar sajten,
kör `tests/smoke` mot teststegets CloudFront-adress och driftsätter produktionen bara om
röktesterna går igenom. För hand:
`uv run pytest tests/smoke --base-url https://test.djpiggvar.zappiamo.se --testmiljo`.

**Innehållet vid en driftsättning** (T382, T409, research R61): teststeget och produktionen byggs
från Sanity, produktionen sedan 2026-12-30 (T118). Tas repo-variabeln
`SANITY_PROJEKT_ID_PRODUKTION` bort byggs produktionen från ögonblicksbilden igen vid nästa
driftsättning. Klarar det senaste innehållet inte kontrollerna
används det senast fungerande, och går inte heller det att bygga driftsätts bara servern. Ett
felmejl säger vilket. Rätta då innehållet i Studio och publicera, eller kör om *Driftsättning*
under Actions. Är körningen röd i jobbet sist har sidorna inte uppdaterats, så en
säkerhetsrättelse i sidorna har inte nått ut.

Driftsatta resurser (eu-north-1): HTTP API `otyiljqdf4`, CloudFront `E3I5ENTN4T7DEC`
(`delkodtg3ccwo.cloudfront.net`), bucket `djpiggvarsite-sajtbucket2728c516-l6a3covsa1nd`.
Teststeget: HTTP API `8493e275m6`, tabell `djpiggvar-test`, CloudFront `E3C2Z1SA22HUIP`
(`d26c0iu9nei36s.cloudfront.net`), bucket `djpiggvartestsite-sajtbucket2728c516-xitenykuijmf`.

## 3. GitHub

- [x] Lägg in repo-variabeln `AWS_ROLE_ARN` = ARN för rollen `djpiggvar-github-driftsattning` (2026-12-12)
      (Settings → Secrets and variables → Actions → Variables). Ingen hemlighet behövs.
- [x] Skydda `main` (2026-12-12). **Ersatt samma dag av rulesetet *main* (se T172 nedan).**
      Punkten och PUT-kommandot står kvar som historik för det klassiska grenskyddet. Kräv PR och grön CI (jobben *Lint, typkontroll, arkitektur och
      tester*, *Bygge, sajttester och end-to-end* och *Syntes av infrastrukturen*). Gäller även
      administratörer. Inget krav på godkännande från granskare (ensam ägare), inget krav på att
      grenen är uppdaterad mot `main`, ingen force-push och ingen borttagning av `main`.
      *Granskningsunderlag* är medvetet inte ett krav, eftersom det hoppas över för utkast och för
      PR:er som inte kan ändra sajten (R30, R66). Satt med `gh api -X PUT repos/Zappiamo-AB/dj-piggvar/branches/main/protection`;
      inställningen låg under Settings → Branches.
- [x] Ta bort grenar automatiskt efter merge (2026-12-12, Settings → General).
- Granskningsunderlaget (T465, research R66 punkt 2): CI kör end-to-end-testerna en gång per commit
  och sparar bevisen, bilderna och videorna som artefakten `granskning-efter`, också i ett utkast.
  `.github/workflows/underlag.yml` tar skärmbilderna av `main` och publicerar underlaget. Det
  anropas av CI vid en push, och av *Granskning* när PR:en markeras som klar eller får etiketten
  `skärmbilder`. Pågår CI för commiten väntar publiceringen på sajtjobbet, i högst 45 minuter.
  - Är sajtjobbet inte grönt publiceras inget, och etiketten är kvar. Rätta och pusha.
  - Artefakten sparas i 14 dagar. Fallerar steget som hämtar den, till exempel för ett äldre
    utkast: kör om hela CI-körningen för PR:ens senaste commit, och sedan körningen av
    *Granskning*. Var PR:en redan klar för granskning, eller hade etiketten, vid den senaste
    pushen räcker det att köra om CI, som då publicerar underlaget själv.
  - Markeras PR:en som klar, eller får etiketten, efter att en annan PR har mergats är
    skärmbilderna före tagna av en nyare `main` än bilderna efter. Den andra PR:ens ändringar kan då
    synas som om den här PR:en tog bort dem. En ny push tar om båda från samma `main`.
  - PR:er från en fork och från Dependabot får inget underlag, eftersom deras token bara läser.
    Bilderna finns då under *Artifacts* i CI-körningen.
- En push med bara dokument (T466, research R66 punkt 3): har bara `.md`-filer i `specs/` och
  `docs/` eller `CLAUDE.md` i roten ändrats sedan PR:ens senaste commit där allt kördes och var
  grönt, kör CI bara `make check-dok`. Måtten och granskningsunderlaget kommer då från den commiten.
  Jobbet *Räcker kontrollerna för dokument?* avgör det med `scripts/dokumentpush.py`.
  - **Vilken commit bygger resultatet på?** Öppna CI-körningen. Sammanfattningen för vart och ett av
    de fyra krävda jobben har commitens sha och en länk till körningen där allt kördes. Saknas raden
    kördes allt. Kommentaren med måtten länkar också dit.
  - **Varför kördes allt?** Skälet står i loggen för steget *Jämför med PR:ens senaste gröna
    commit*. Står det inget skäl där gick måtten eller granskningsunderlaget inte att hämta eller
    spara om, och då står felet i något av stegen efter. Ett underlag som är äldre än 14 dagar är
    inget skäl. Har en körning av allt blivit röd efter den gröna commiten, till exempel en
    dokumentkörning som startades om, körs allt tills en körning av allt är grön.
  - **Så får du allt att köras:** välj *Re-run all jobs* i CI-körningen. En körning som startas om
    kör alltid allt, och det gör också CI för en PR som stängs och öppnas på nytt.
    *Re-run failed jobs* räcker inte, eftersom den behåller beslutet.
  - Avbryts en körning innan beslutet är taget blir *Syntes av infrastrukturen* röd med avsikt. De
    andra krävda jobben hoppas då över, och GitHub räknar ett överhoppat jobb som godkänt.
  - En klar PR som redan har underlaget får inga nya skärmbilder. Finns bilderna men inte
    kommentaren, för att körningen avbröts mitt i publiceringen: kör om hela CI-körningen.
- [x] Koppla CodeScene till repot (2026-12-12): GitHub-appen *CodeScene Access* installerad för
      `dj-piggvar`, projekt på codescene.io och PR-integrationen påslagen med profilen
      *Clean Code Collective* (ingen fil får sjunka i kodhälsa, constitution III). *Pay down tech
      debt* valdes bort tills det finns hotspots med refaktoreringsmål. Kontrollen
      *CodeScene Code Health Review (main)* är ett krav i rulesetet *main*, utöver de tre
      CI-jobben. Grinden kräver 10,0 och inga kritiska regler för nya filer, så kör `code_health_review` med
      CodeScene-MCP:n före commit (constitution III).
      - Sedan T361 (research R58) står grindarna som kod i `.codescene/custom-quality-gates.json`,
        med samma nivå som *Clean Code Collective*. CodeScene läser filen från PR:ens gren, så en
        PR som skapades före ändringen får grindarna först efter en ombasering på `main`.
- [x] Byt projektet *dj-piggvar* i CodeScene till egna grindar (*Configuration as code*) när
      T361 är mergad, inte före: utan filen på `main` stänger bytet alla grindar (research R58
      punkt 3). Bytt av ägaren 2026-12-25, efter mergen av #197.
- [x] Nedgradera CodeScene till Community Edition när Pro-trialen gått ut (research R59,
      2026-12-28): projektet skapat igen som publikt projekt (id 89826, namnet *Zappiamo*) med
      *Configuration as code*, *Create a review in the Pull Request* och utan *Ignore PR Stacks*.
      Står kontrollen *CodeScene Code Health Review (main)* som `skipped` granskar CodeScene inte,
      fast rulesetet släpper igenom PR:en: kontrollera planen och projektet på codescene.io och
      kör kontrollen igen innan merge.
- [x] Agentgranskning (research R32, T164, 2026-12-12): lägg in hemligheten
      `CLAUDE_CODE_OAUTH_TOKEN` (Settings → Secrets and variables → Actions → Secrets) med en
      token från `claude setup-token` på ägarens Claude-abonnemang. Utan hemligheten hoppar
      arbetsflödet *Agentgranskning* över granskningen med en notis. Det är medvetet inget krav i
      grenskyddet. Token är långlivad: byt den om den kan ha läckt, och när den går ut.
      - Sedan T312 (research R46 punkt 1) arbetar granskaren med jobbets token
        (`github_token: ${{ github.token }}`), inte med en token för Claude GitHub App
        (https://github.com/apps/claude), som installerades på repot 2026-12-12. Arbetsflödets
        `permissions:` avgör alltså vad granskarens `gh` får göra: läsning, och skrivrätt bara
        till PR:ens kommentarer. Granskningen postas av `github-actions[bot]` i stället för
        `claude[bot]`. Arbetsflödet behöver inte appen längre.
- [x] Avbockning efter merge (research R33, T172, 2026-12-12): arbetsflödet *Bocka av* pushar
      avbockningarna i `tasks.md` till `main` med en deploy-nyckel. Det klassiska grenskyddet
      släpper inte förbi något, så skyddet är flyttat till rulesetet *main* med samma krav, där
      bara deploy-nycklar får gå förbi (Settings → Rules → Rulesets). Utan nyckeln hoppar
      arbetsflödet över avbockningen med en varning, och då bockas uppgifterna av för hand.
      - Deploy-nycklar är påslagna för organisationen Zappiamo-AB (Settings → Member
        privileges), eftersom de var avstängda. Se över det när någon mer blir administratör.
      - Nyckeln *Bocka av (R33)* kan pusha förbi kraven för en merge, och merge till `main`
        driftsätter. Den kan inte ta bort `main` eller skriva om historiken (rulesetet
        *main-historik*), och arbetsflödet *Kontrollera main* blir rött om en commit utanför en
        PR ändrar något annat än `specs/*/tasks.md` och `docs/matt/historik.json` (T333). Den privata delen finns bara i miljön `bocka-av`. Byt nyckeln en gång om
        året och direkt om den kan ha läckt: ta bort den under Settings → Deploy keys och kör
        steg 1 nedan igen.

      ```sh
      R=repos/Zappiamo-AB/dj-piggvar
      # 1. Nyckeln. Den privata delen finns bara i miljön bocka-av, som bara main får använda.
      ssh-keygen -t ed25519 -N "" -C bocka-av -f ./bocka-av
      gh repo deploy-key add ./bocka-av.pub --allow-write --title "Bocka av (R33)"
      gh api -X PUT $R/environments/bocka-av --input - <<'EOF'
      {"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
      EOF
      gh api -X POST $R/environments/bocka-av/deployment-branch-policies -f name=main -f type=branch
      gh secret set BOCKA_AV_NYCKEL --env bocka-av < ./bocka-av
      rm ./bocka-av ./bocka-av.pub

      # 2. Två ruleset (T310, research R53 punkt 5). Det första saknar undantag: ingen får ta
      #    bort main eller skriva om historiken. Det andra har kraven för en merge, och bara
      #    där får deploy-nycklar gå förbi. Ett undantag kan inte gälla en enskild nyckel, så
      #    repot har bara nyckeln för Bocka av. Push-ruleset finns inte för publika repon.
      gh api -X POST $R/rulesets --input - <<'EOF'
      {"name": "main-historik", "target": "branch", "enforcement": "active",
       "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
       "bypass_actors": [],
       "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}
      EOF
      gh api -X POST $R/rulesets --input - <<'EOF'
      {"name": "main", "target": "branch", "enforcement": "active",
       "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
       "bypass_actors": [{"actor_type": "DeployKey", "bypass_mode": "always"}],
       "rules": [
         {"type": "pull_request", "parameters": {"required_approving_review_count": 0,
           "dismiss_stale_reviews_on_push": false, "require_code_owner_review": false,
           "require_last_push_approval": false, "required_review_thread_resolution": false}},
         {"type": "required_status_checks", "parameters": {
           "strict_required_status_checks_policy": false,
           "required_status_checks": [
             {"context": "Lint, typkontroll, arkitektur och tester", "integration_id": 15368},
             {"context": "Bygge, sajttester och end-to-end", "integration_id": 15368},
             {"context": "Syntes av infrastrukturen", "integration_id": 15368},
             {"context": "CodeScene Code Health Review (main)", "integration_id": 3755875},
             {"context": "Ägarens godkännande", "integration_id": 15368}]}}]}
      EOF
      # 3. När rulesetet visar samma krav (gh api $R/rules/branches/main): ta bort det klassiska
      #    skyddet. Gjort 2026-12-12; PR #30 var blockerad av rulesetet medan kontrollerna körde.
      gh api -X DELETE $R/branches/main/protection
      ```
- [x] Framdrift på boarden (T173, 2026-12-12): jobbet *framdrift* i *Bocka av* skriver
      klara/alla i fältet Framdrift på projektboarden med hemligheten `PROJEKT_TOKEN` i miljön
      `bocka-av`. Utan hemligheten hoppas boarden över med en varning, och då uppdateras fältet
      för hand.
      - Tokenen är en fine-grained personal access token hos Jonas: ägare Zappiamo-AB, läsrätt
        till publika repon och bara *Projects: Read and write* för organisationen. Den går ut
        efter ett år. Skapa en ny i god tid (github.com/settings/personal-access-tokens/new, samma
        inställningar) och byt värdet med `gh secret set PROJEKT_TOKEN --env bocka-av`.
- [x] GitHub-app för autonoma agentsessioner (research R34 punkt 1, T195, 2026-12-13): appen
      `dj-piggvar-agent` ägs av organisationen och är installerad bara på `dj-piggvar`. Alla
      autonoma sessioner delar den, och deras PR:er kommer från `dj-piggvar-agent[bot]`.
      - Skapad under Zappiamo-AB → Settings → Developer settings → GitHub Apps. Webhooken är
        avstängd, inga händelser, och appen kan bara installeras på det egna kontot.
      - Rättigheter: *Contents*, *Pull requests* och *Issues* med skrivrätt, organisationens
        *Projects* med skrivrätt (Status på boarden) och *Metadata* med läsrätt. **Inte
        *Workflows***, så GitHub nekar en push från appen som ändrar `.github/workflows/`.
      - App ID 6193059, Client ID `Iv23liIGKcbdWjErZjLo`, Installation ID 192315065. De är inte
        hemliga. Installationen ses och ändras på
        github.com/organizations/Zappiamo-AB/settings/installations/192315065.
      - Den privata nyckeln ligger i ett eget valv i 1Password och finns inte på disken. Med
        nyckeln går det att skriva till repot som appen. Byt den en gång om året och direkt om
        den kan ha läckt: skapa en ny under appens *Private keys*, lägg den i valvet och ta bort
        den gamla hos GitHub.
      - I samma valv ligger en token från `claude setup-token` för sessionernas inloggning i
        Claude Code. Den är långlivad: byt den om den kan ha läckt, och när den går ut.
      - Tjänstekontot `github-agentic-development` i 1Password (T211, research R34) har bara
        läsrätt till det valvet. Dess token ligger i valvet *1password service accounts*, i
        objektet *Service Account Auth Token: github-agentic-development*, och platsen står
        med objektets id i `DJPIGGVAR_TJANSTEKONTO` i inställningsfilen
        (`docs/autonomt.md`). Med token går det att läsa appens nyckel och Claude-token utan
        Touch ID. Token har inget slutdatum, eftersom 1Password inte lät oss sätta något
        (T299, research R34). Den byttes senast 2026-12-20. Byt den en gång om året, nästa
        gång senast 2027-12-20, och direkt om den kan ha läckt: återkalla den och skapa en
        ny under 1Password → Developer → Service Accounts. Den nya token hamnar i ett nytt
        objekt med ett nytt id, så rätta också `DJPIGGVAR_TJANSTEKONTO` i inställningsfilen
        och byt kopian i nyckelringen (`docs/autonomt.md`, *Starta en session*).
      - Kontrollera rättigheterna:
        `gh api orgs/Zappiamo-AB/installations --jq '.installations[] | select(.app_id==6193059) | .permissions'`
- [x] Statusen *Ägarens godkännande* (research R34 punkt 1, T200, 2026-12-13) ersätter
      rulesetet *main-godkannande* nedan, som låste ägarens egna PR:er i Orca. Stegen gjordes i
      ordning när arbetsflödet `agarens-godkannande.yml` fanns på `main`. På #55 sattes statusen
      av `github-actions[bot]` och var grön, och PR:en gick sedan att merga utan att gå förbi
      någon regel:
      1. Öppna en PR och kontrollera att statusen sätts och att den kommer från GitHub Actions
         (`gh api repos/Zappiamo-AB/dj-piggvar/commits/<sha>/statuses --jq '.[] | {context, state, creator: .creator.login}'`).
      2. Lägg till `{"context": "Ägarens godkännande", "integration_id": 15368}` bland
         `required_status_checks` i rulesetet *main* (`gh api -X PUT .../rulesets/29375112`).
         En PR som öppnades före arbetsflödet saknar statusen tills den får en ny push.
      3. Ta bort rulesetet *main-godkannande* (`gh api -X DELETE .../rulesets/29404021`).
- [x] Krav på ett godkännande (research R34 punkt 1, T195, 2026-12-13). **Ersatt samma dag av
      statusen ovan (T200), och rulesetet är borttaget.** Punkten står kvar som historik. Rulesetet
      *main-godkannande* kräver ett godkännande på PR:er mot `main`. Godkännandet faller när
      något nytt pushas, och den som pushade sist kan inte godkänna. En PR från appen kan
      alltså inte mergas utan ägaren.
      - Organisationens administratör får gå förbi kravet vid merge av en PR, eftersom
        organisationen har en medlem och ingen kan godkänna sin egen PR. Ägaren mergar sina
        egna PR:er med *Merge without waiting for requirements to be met* eller
        `gh pr merge --admin`. Skyddet gäller alltså de autonoma sessionerna, inte en session
        med ägarens inloggning. Se över undantaget när någon mer blir administratör.
      - Deploy-nycklar får gå förbi, så att *Bocka av* kan pusha till `main` (R33).
      - Kontrollerna i CI ligger kvar i rulesetet *main*, som ingen administratör får gå förbi.

      ```sh
      gh api -X POST repos/Zappiamo-AB/dj-piggvar/rulesets --input - <<'EOF'
      {"name": "main-godkannande", "target": "branch", "enforcement": "active",
       "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
       "bypass_actors": [
         {"actor_type": "DeployKey", "bypass_mode": "always"},
         {"actor_id": 1, "actor_type": "OrganizationAdmin", "bypass_mode": "pull_request"}],
       "rules": [
         {"type": "pull_request", "parameters": {"required_approving_review_count": 1,
           "dismiss_stale_reviews_on_push": true, "require_code_owner_review": false,
           "require_last_push_approval": true, "required_review_thread_resolution": false}}]}
      EOF
      ```
- [x] Kontrollera appen med dess egen token (T195, 2026-12-13). Prövat med
      `scripts/agenttoken.py` på två prov-PR:er, #58 (appens) och #59 (ägarens), som är stängda:
      - Appen kan pusha en gren med `git push`, göra en commit med contents-API:t och öppna en
        PR. PR:en skapas av `dj-piggvar-agent[bot]`, och arbetsflödena i CI startar.
      - Statusen *Ägarens godkännande* är röd på appens PR. Den blir grön när ägaren godkänner
        och röd igen när appen pushar efter godkännandet.
      - Statusen blir röd på en av ägarens PR:er när appen ändrar grenen, både med `git push`
        och med contents-API:t. Grenens aktivitet visar appen som aktör i båda fallen.
      - GitHub nekar appen att merga (405, kontrollerna är inte gröna), att lägga till ett
        arbetsflöde (403) och att godkänna sin egen PR (422).
      - Token från skriptet når bara `dj-piggvar`.
- [x] Kontrollera att agentgranskningen körs på en PR som appen öppnar (T195, 2026-12-13).
      Granskningen skrevs på prov-PR:en #62 av `claude[bot]` när appen öppnade den. Tre hinder
      hittades på vägen:
      - Granskningen hoppades över, eftersom statusen *Ägarens godkännande* räknades som en röd
        obligatorisk kontroll (#58). Rättat i `.github/workflows/agentgranskning.yml` (#60, T195).
      - `anthropics/claude-code-action` nekade körningen: "Workflow initiated by non-human
        actor: dj-piggvar-agent". Appen står nu i `allowed_bots` (#64).
      - Action:en nekar också en PR vars gren har ett äldre `agentgranskning.yml` än `main`:
        "No token was issued". **En gren som skapades före en ändring av arbetsflödet måste
        uppdateras mot `main` innan den granskas.** Appen kan göra det själv med
        `PUT /pulls/<nummer>/update-branch`, trots att den saknar rätt till arbetsflöden.

## 4. Larm

- [x] Bekräfta prenumerationen på SNS-ämnet *DJ Piggvar larm* i mejlet från AWS (T271,
      2026-12-22). Den första prenumerationen från DriftStack togs bort av SNS efter 48 timmar
      utan bekräftelse. En ny skapades för hand med `Subscribe` (e-post till
      djpiggvar@zappiamo.se) och bekräftades. CloudFormation vet inte om det: resursen i
      DriftStack pekar på den borttagna prenumerationen. Ersätts resursen vid en senare
      driftsättning kan det bli två prenumerationer, och då tas den som skapades för hand bort.
      Bekräftelsemejlet från AWS fastnade i Google-gruppens moderering och godkändes där.
- [x] Google-gruppen djpiggvar släpper igenom larmen (2026-12-22, ägaren): *Moderering av
      meddelanden* är *Ingen moderering* och *Hantering av skräppost* hoppar över
      modereringskön. Ägarens Gmail har ett filter för `no-reply@sns.amazonaws.com` som aldrig
      skickar till skräppost och markerar som viktigt. Ett andra provmeddelande kom direkt till
      inkorgen. Budgetlarmet har en annan avsändare och läggs till i filtret när det första
      mejlet kommer.
- [ ] Kontrollera att budgetlarmet `djpiggvar-manadsbudget` skickar till djpiggvar@zappiamo.se.

Larmen till larmämnet `djpiggvar-larm`:

| Larm | Stack | Går när | Källa |
|------|-------|---------|-------|
| `KonInteTom` | Api, båda stegen | Ett mejl ligger i kön för misslyckade utskick | T077 |
| `BekraftelsetakLarm` | Api, båda stegen | API-Lambdan har loggat `bekraftelsetak_natt`: taket på 30 bekräftelser per dygn är nått (FR-059). Mätvärdet `BekraftelsetakNatt` i namnrymden med stegets prefix | T311, research R51 |
| `SesRykteStudsar` | Drift | SES-kontots `Reputation.BounceRate` når 0,05 | T329, research R51 |
| `SesRykteKlagomal` | Drift | SES-kontots `Reputation.ComplaintRate` når 0,001 | T329, research R51 |
| `MycketAnropPerTimme` och `MycketBytesPerTimme` | Drift | Trafiken till båda sajterna den senaste timmen når 10 000 anrop eller 2 GB (§12) | T458, research R63 |
| `VaktenHarSlutat` | Drift | Trafikvakten har inte skrivit något mätvärde på 30 minuter (§12) | T458, research R63 |

Når taket nås får besökarna ingen bekräftelse resten av dygnet (UTC), men förfrågningarna sparas
och DJ-mejlet säger att bekräftelsen inte skickades. Se efter i loggen om förfrågningarna ser
riktiga ut. Larmen når ingen förrän prenumerationen ovan är bekräftad (T271).

## 5. Svarstid för prisförslag (T057, SC-001)

Mätt 2026-12-12 i produktion efter driftsättningen av #40: `POST /api/prisforslag` med JSON
via https://djpiggvar.zappiamo.se, med `curl` från utvecklarens dator. Tiderna i Lambdan kommer från
REPORT-raderna i loggruppen `DjPiggvarApi-ApiLoggar…`. Lambdan har 512 MB på arm64.

| Läge | Klienten, hela vägen | I Lambdan |
|------|----------------------|-----------|
| Kall start (ny instans efter 18 min utan anrop) | 1,62 s | uppstart 684 ms + anrop 471 ms = 1,16 s |
| Kall start efter driftsättningen | ej mätt i klienten | uppstart 683 ms + anrop 509 ms = 1,19 s |
| Varmt (8 anrop) | 0,16–0,44 s, en avvikare på 1,86 s | 7–9 ms |

**Resultat mot SC-001** (uppdaterat prisförslag inom 1 s efter ändringen, och kalkylatorn
väntar 250 ms innan den anropar):
- Varmt: klaras med god marginal, cirka 0,4–0,7 s.
- Kall start: **klaras inte**, cirka 1,9 s. Research R1 räknade med 0,5–0,8 s. Ungefär 0,45 s
  går åt mellan klienten och Lambdan (CloudFront, API Gateway och nya anslutningar), och
  resten är uppstarten: importen av `boto3`, `jinja2` och Pydantic, och det första anropet
  som läser prisreglerna och postnummertabellen och skapar DynamoDB-klienten. Med 512 MB
  får Lambdan ungefär en tredjedels processorkärna. Åtgärden är uppgiften T186.
- Avvikaren på 1,86 s varmt låg utanför Lambdan (8 ms där), alltså i nätet eller CloudFront.

### Kall start i teststacken (T186, 2026-12-15)

Mätt mot teststegets CloudFront (`d26c0iu9nei36s.cloudfront.net`) med samma anrop. Varje
ändring av Lambdans minne eller kod ger en ny instans, så en kall start kan tvingas fram utan att
vänta. Minnet växlades mellan till exempel 1769 och 1770 MB. Paketet med `.pyc` laddades upp för
hand, och Lambdan återställdes efteråt. Motiveringen står i research R1, *Kall start*.

| Läge | Kalla starter | Klienten | Uppstart | Första anropet |
|------|---------------|----------|----------|----------------|
| 512 MB, som förut | 3 | 1,63–1,90 s | 650–797 ms | 496–574 ms |
| 1769 MB | 3 | 1,10–1,15 s | 631–662 ms | 165–187 ms |
| 512 MB med `.pyc` | 1 | 1,53 s | 445 ms | 543 ms |
| **1769 MB med `.pyc`** (T186) | 3 | **0,82–0,88 s** | 423–430 ms | 174–180 ms |

Varmt: 0,13–0,32 s i klienten och 6–9 ms i Lambdan. En avvikare på 1,30 s, med 6 ms i Lambdan,
låg utanför Lambdan, som i T057.

Prövat 2026-12-16 och återställt (research R1, *Prövat och återställt*): DynamoDB-klienten med
botocore direkt och Jinja2 laddat först vid HTML-svar, ovanpå 1769 MB med `.pyc`. Fem kalla
starter gav 0,79–1,05 s i klienten, uppstart 367–381 ms (en avvikare på 655 ms) och första
anropet 160–173 ms.

**Resultat mot SC-001**: med kalkylatorns 250 ms blir kall start cirka 1,1 s, mot 1,9 s förut.
Det är cirka 0,1 s över SC-001. Ägaren godtar det tills vidare (2026-12-16). Vad som återstår
står i research R1.

### Kall start i produktion (T249, 2026-12-16)

Mätt mot https://djpiggvar.zappiamo.se efter driftsättningen av T186 (1769 MB med `.pyc`), med
samma anrop och `curl` från utvecklarens dator. Tre omgångar med cirka 21 minuters mellanrum, utan
andra anrop däremellan. Varje omgång var ett kallt anrop följt av tio varma.

| Kall start (UTC) | Klienten | Uppstart | Första anropet | I Lambdan totalt |
|------------------|----------|----------|----------------|------------------|
| 21:43 | 1,19 s | 430 ms | 190 ms | 0,62 s |
| 22:04 | 1,15 s | 469 ms | 191 ms | 0,66 s |
| 22:26 | 1,07 s | 452 ms | 178 ms | 0,63 s |

Varmt (30 anrop): 0,14–0,32 s i klienten och 7–9 ms i Lambdan. Avvikaren från T057 kom inte
tillbaka.

**Resultat mot SC-001**: i Lambdan blir det som i teststacken, cirka 0,63 s mot 1,16 s förut.
Utanför Lambdan går 0,44–0,57 s, mot cirka 0,25 s i teststacken, ungefär som de 0,45 s i T057.
Med kalkylatorns 250 ms blir kall start cirka 1,3–1,45 s, mot 1,9 s förut. `curl` öppnar en ny
anslutning med DNS-uppslag och TLS för varje anrop, medan en besökare redan har en öppen
anslutning till samma värd när sidan har laddats. Siffrorna är därför troligen något högre än
vad en besökare upplever. Ägaren godtar prestandan tills vidare och vill pröva den själv innan
nya beslut fattas (2026-12-17, research R1, *Avvikelse från SC-001*).

Kall start mäts igen efter US2, när mejl-Lambdan och fler beroenden kommer.

## 6. Mejl via SES (T080, T188)

Från och med T430 skickas mejlen från `boka@djpiggvar.se` via identiteten `djpiggvar.se` i
`DjPiggvarDoman` (§11). Felsök den med kommandot sist i avsnittet och `djpiggvar.se` som identitet.

Den gamla identiteten `zappiamo.se` är borttagen ur `DjPiggvarDrift` (T436, 2026-12-31), eftersom
den nya avsändaren är prövad i produktion (T431, T435). Resten av avsnittet beskriver hur den sattes upp.

- [x] Ta bort den gamla identitetens fem poster hos GoDaddy för zappiamo.se (ägaren, efter
      driftsättningen av T436), gjort 2026-12-31:
  - CNAME `3o46koydq3h4z3yateydasarxpzcxkx4._domainkey`
  - CNAME `u4uryyrfc6rktarjrpzbusxczew7btar._domainkey`
  - CNAME `a4mlqdyqecp2wogy4qsumgdetn44shka._domainkey`
  - MX `bounce`
  - TXT `bounce`

  Rör inte `google._domainkey`, SPF, DMARC och MX för själva zappiamo.se, som hör till företagets
  mejl, och inte `djpiggvar` och `test.djpiggvar`, som hör till sajten.

Stegen följer quickstart.md §8 steg 3–5 och research R6. SES-kontot i eu-north-1 har
produktionsåtkomst (ärende 179712109400620, status GRANTED, kontrollerat 2026-12-13), så mejl
kan gå till alla adresser när identiteten är verifierad.

- [x] Ansökan om att lämna sandlådan skickad 2026-12-13 med
      `sesv2 put-account-details` (typ TRANSACTIONAL, webbplats https://djpiggvar.zappiamo.se/,
      språk engelska). Beviljad samma dag (`ProductionAccessEnabled: true`).
- [x] DMARC finns för zappiamo.se (2026-12-13): `v=DMARC1; p=none; rua=mailto:dmarc@zappiamo.com`.
      SPF för zappiamo.se pekar på Google Workspace och ändras inte.
- [x] Skapa SES-identiteten `zappiamo.se` med Easy DKIM och MAIL FROM `bounce.zappiamo.se` (T188).
      Den skapas av `DjPiggvarDrift` vid driftsättningen efter merge. Skapad 2026-12-13.
- [x] Lägg in posterna hos GoDaddy (T080), gjort 2026-12-13. De tre DKIM-CNAME finns som utdata från stacken:

  ```sh
  aws cloudformation describe-stacks --stack-name DjPiggvarDrift --profile zappiamo \
    --region eu-north-1 --query "Stacks[0].Outputs[?starts_with(OutputKey, 'SesDkim')]"
  ```

  Namnet är `<token>._domainkey.zappiamo.se` och värdet `<token>.dkim.amazonses.com`.
  GoDaddy lägger själv till domänen, så ange bara `<token>._domainkey` som namn.
  För `bounce.zappiamo.se` (namnet `bounce` hos GoDaddy):

  - MX med prioritet 10: `feedback-smtp.eu-north-1.amazonses.com`
  - TXT: `v=spf1 include:amazonses.com ~all`

  Jämför med värdena som SES-konsolen visar under identiteten innan de läggs in.
- [x] Kontrollera att identiteten blir verifierad (DKIM `SUCCESS`, MAIL FROM `SUCCESS`).
      Verifierad 2026-12-13 inom några minuter efter att posterna lagts in:

  ```sh
  aws sesv2 get-email-identity --email-identity zappiamo.se --profile zappiamo \
    --region eu-north-1 \
    --query "{sending: VerifiedForSendingStatus, dkim: DkimAttributes.Status, mailFrom: MailFromAttributes.MailFromDomainStatus}"
  ```

## 7. Kontroll av bokningsförfrågan i produktion (T081)

Kontrollen följer quickstart.md §9 och §10.

- [x] Båda mejlen kommer fram inom 5 minuter (SC-004). Förfrågan DP-7B35JF skickades
      2026-12-18 kl. 15.29, och DJ-mejlet har `Date` 14:29:54 UTC, alltså samma minut. Loggen
      har `mejl_skickat` för `dj` och `besokare` med SES-id, och ägaren fick mejlen.
- [x] Posten har `radera_efter` satt. Kontrollerat för DP-JHBSG5 2026-12-17. Det
      kontrollerades inte för DP-7B35JF innan den raderades, men ägaren godtog DP-JHBSG5 som
      belägg 2026-12-19.
- [x] Ett svar på DJ-mejlet går till besökaren (Reply-To). 2026-12-18 gick Tures svar till
      gruppen: Google-gruppen djpiggvar skrev om `Reply-To` till djpiggvar@zappiamo.com och lade
      `[DJ Piggvar]` i ämnet. Ägaren ändrade *Publicera svar till* till *En mottagare som
      avsändaren väljer*. 2026-12-19 kom svaret på DJ-mejlet för DP-2MSGKF fram till besökaren.
- [x] Larmet når djpiggvar@zappiamo.se (T271, 2026-12-22). Larmet `KonInteTom` gick till ALARM
      2026-12-18 när två misslyckade utskick låg i kön, men då var prenumerationen på larmämnet
      obekräftad (§4). Supportärendet hos AWS hamnade hos fel team och ledde ingenstans. När
      prenumerationen var bekräftad skickades ett provmeddelande till `djpiggvar-larm`
      (*Prov av larmet för DJ Piggvar (T271)*), och det kom fram direkt till gruppens
      mottagare, utan moderering.

Så gick felsökningen, som stöd för nästa gång:

1. DP-JHBSG5 (2026-12-17): båda mejlen `misslyckat` efter 10 försök, och loggen sade inte
   varför. Loggposterna nådde inte CloudWatch och orsaken var bara `ClientError` (T257, #126).
2. DP-R1VMM1 (2026-12-18): `AccessDeniedException`. Resursen `identity/*` (T256, #126) räckte
   inte. IAM-simulatorn sade att rollen fick `ses:SendEmail` och förklarade inget.
3. SES eget felmeddelande fick vi med en tillfällig IAM-roll med exakt Lambdans rätt, som
   ägaren fick anta, och ett rått mejl till `success@simulator.amazonses.com`:
   *not authorized to perform 'ses:SendRawEmail' on resource '…:identity/zappiamo.se'*.
   SES v2 `SendEmail` med `Content.Raw` prövas alltså mot `ses:SendRawEmail` (T261, #131).
   Rollen togs bort direkt efteråt.
4. Kön för misslyckade utskick tömdes och de tre testförfrågningarna raderades ur tabellen
   2026-12-18.

## 8. Ekonomikorgen (T141)

Adressen för fakturor och annat som rör ekonomin är `faktura_epost` i `config/foretag.toml`.
Kontaktsidan visar den.

- [x] Google-gruppen *Ekonomi* skapad i Google Workspace (admin.google.com → Directory →
      Groups), 2026-12-25. Gruppens adress är `ekonomi@zappiamo.com`. `zappiamo.se` är ett
      domänalias i Workspace, så `ekonomi@zappiamo.se` når gruppen utan alias. Ägaren valde
      namnet *ekonomi* i stället för *faktura*, så att gruppen täcker mer än fakturor.
- [x] Åtkomsten är *Custom* med *Anyone can post content*, så att externa avsändare når gruppen.
      Ägaren är medlem och får varje mejl.
- [x] Ett testmejl till `ekonomi@zappiamo.se` kom fram, 2026-12-25.
- Gruppaliaset `faktura` ger både `faktura@zappiamo.com` och `faktura@zappiamo.se`, eftersom
  gruppalias följer med till ett domänalias. Den 25 december såg det ut att inte fungera, men den
  30 december kom ett testmejl utifrån till `faktura@zappiamo.se` fram via gruppen. Sajten
  visar `ekonomi@zappiamo.se`.

## 9. Sökmotorer (T100, T428, FR-053)

- [x] Google Search Console: domänegenskapen `zappiamo.se` var redan verifierad med TXT-posten
      `google-site-verification` på `@` hos GoDaddy, så ingen ny post behövdes. Egenskapen
      omfattar `djpiggvar.zappiamo.se`. En TXT-post på `djpiggvar` går inte, eftersom namnet är
      en CNAME till CloudFront.
- [x] Webbplatskartan `https://djpiggvar.zappiamo.se/sitemap.xml` inskickad i Search Console
      (Sitemaps), 2026-12-25.
- [x] Bing Webmaster Tools: sajten importerad från Google Search Console, med webbplatskartan,
      2026-12-25. Bing verifierar inte med TXT, och importen ersätter verifieringen.
- Search Console → Settings → *Search generative AI* står på *Include*, så Googles AI-svar får
  använda sidorna.
- Bing får dessutom ändrade sidor via IndexNow vid varje driftsättning (T099).
- [x] Bytet till `https://djpiggvar.se` (T428, 2026-12-30). I Search Console: domänegenskapen
      `djpiggvar.se`, webbplatskartan `https://djpiggvar.se/sitemap.xml` och adressändringen.
      Adressändringen görs från en egen egenskap av typen *URL prefix*,
      `https://djpiggvar.zappiamo.se/`. Görs den från `zappiamo.se` gäller flytten hela den domänen.
- [x] Bing Webmaster Tools: `djpiggvar.se` importerad från Search Console (T428, 2026-12-30).
      Webbplatskartan skickas in med `djpiggvar.se` vald. Under `zappiamo.se` nekas den med
      *Feed url is not part of the site*.
- [x] Länkar till sajten på andra ställen pekar på `https://djpiggvar.se` (T428, 2026-12-30).
      Länkar till den gamla adressen slutar fungera när den läggs ner (T451, avsnitt 2).

### Strukturerad data i Googles och schema.orgs verktyg (T137, SC-006)

Kontrollerat 2027-01-02 mot produktionen, en sida per sidtyp, i
[Rich Results Test](https://search.google.com/test/rich-results) och
[validator.schema.org](https://validator.schema.org/). Alla 22 testerna är körda och ger **0 fel**.
Google anser att alla elva sidorna kan få utökade resultat ("Valid items are eligible for Google
Search's rich results").

| Sida | Google: typer | Fel | Varningar | schema.org: typer | Fel | Varningar |
|------|---------------|-----|-----------|-------------------|-----|-----------|
| `/` | Local businesses, Organization | 0 | 2 | `WebPage`, `EntertainmentBusiness`, `WebSite` | 0 | 0 |
| `/brollop/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `Service` | 0 | 0 |
| `/dj-goteborg/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `Service` | 0 | 0 |
| `/pris-och-boka/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `Service` | 0 | 0 |
| `/vanliga-fragor/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `EntertainmentBusiness`, `FAQPage` | 0 | 0 |
| `/dj/stig/` | Breadcrumbs, Local businesses, Organization, Profile page | 0 | 3 | `ProfilePage` | 0 | 0 |
| `/om-oss/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `AboutPage` | 0 | 0 |
| `/kontakt/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `EntertainmentBusiness`, `ContactPage` | 0 | 0 |
| `/utrustning/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `Service` | 0 | 0 |
| `/integritet/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `EntertainmentBusiness` | 0 | 0 |
| `/bokningsvillkor/` | Breadcrumbs, Local businesses, Organization | 0 | 2 | `WebPage`, `EntertainmentBusiness` | 0 | 0 |

Googles varningar ("non-critical issues") gäller frivilliga fält och hindrar inte utökade resultat:

- Local businesses, alla sidor: `telephone` och `image` saknas. Telefonen visas inte enligt
  beslutet 2026-12-12 (`config/foretag.toml`).
- Profile page, `/dj/stig/`: "Invalid datetime value for "dateModified"". Värdet är ett datum
  utan klockslag (`2026-12-30`).

Ägarens beslut 2027-01-02: `image` och `dateModified` rättas i T459. `telephone` lämnas som det är.

Detta är inte fel:

- Google listar inte `FAQPage`, `Service`, `WebSite`, `AboutPage` och `ContactPage`, eftersom
  verktyget bara visar typer som kan ge utökade resultat. För `FAQPage` är det väntat
  (research R12).
- schema.org listar bara de yttersta objekten. Verksamheten visas inte för sig när ett annat
  objekt på sidan pekar på den, till exempel `Service` med `provider`.

Sidorna `404`, `tack` och `mojlig_dubblett` är inte med: de har `noindex`, ingen egen adress och
ingen strukturerad data.

## 10. Sanity (T104, T154)

- [x] Testprojektet `djpiggvar-test` på gratisplanen (2026-12-26), projekt-id `7r3tatui`, datasetet
      `production` publikt (research R31). Gratisplanen tillät ett andra projekt.
- [x] Robot-token `github-ci` med rollen Editor, bara för testprojektet, som hemligheten
      `SANITY_TEST_TOKEN` i GitHub-miljön `sanity-test`. Projekt-id:t är variabeln
      `SANITY_PROJEKT_ID` i samma miljö (2026-12-26). Tokenen finns också i 1Password.
      Den går ut 2027-12-26. Förnya den före dess, annars fallerar testerna mot Sanity.
- [x] Alla tokens är genomgångna (2026-12-30, #250): `github-ci` och `github-sakerhetskopia` är de
      enda i Sanity, och båda har en beskrivning där. De och webhookarnas två GitHub-tokens,
      `sanity-webhook-test` och `sanity-webhook-produktion` (webhookarna längre ner i det här
      avsnittet), går ut i slutet av december 2027. Ägarens kalender påminner om förnyelsen 2027-12-06. Förnya så här:
      skapa en ny, byt den där den används, prova och ta sedan bort den gamla.
- [x] `sanity documents validate --file` kräver inloggning. Reglerna prövas med `cms/validera.ts`
      i stället (R31, *Utfall 2026-12-27*).
- Produktionsprojektet `djpiggvar` har id `f43iy1ga` (T104, 2026-12-29). Datasetet `production` är
  publikt (ägarens skärmbild 2026-12-29).
- Produktionsprojektet är på provperioden för Growth och går över till gratisplanen när den är slut,
  omkring 2027-01-25 (ägaren 2026-12-29). Använd inget som bara finns i Growth, som privata dataset eller fler
  roller. Kontrollera efter bytet att planen är Free, att `production` är publikt och vilka
  roller medlemmarna har. Ägarens kalender påminner om kontrollen 2027-01-26, så T104 är klar
  (ägarens beslut 2027-01-01). Medlemmarna är Jonas och Stig, båda Administrator (ägarens
  skärmbild 2027-01-01).
- **Var datan lagras** (kontrollerat 2026-12-29): innehållet ligger hos Google Cloud i Belgien, som
  är primär plats. Sanity anger också USA som behandlingsplats, och bilder och svar kan cachas i
  andra länder ([säkerhetssidan](https://www.sanity.io/security),
  [underbiträden](https://www.sanity.io/third-party-sub-processors)).
- **Personuppgiftsbiträdesavtalet** (version 2026-08-12, kontrollerat 2026-12-29) gäller när villkoren
  accepteras, utan separat underskrift (punkt 12.3). Zappiamo AB är ansvarigt för innehållet och
  Sanity är biträde. EU:s standardavtalsklausuler ingår för överföring utanför EU/EES (punkt 10.2).
  För redigerarnas konton är Sanity självt ansvarigt ([DPA](https://www.sanity.io/legal/dpa)).
  I Sanity finns bara DJ:arnas uppgifter och omdömen, aldrig besökarnas (FR-033, R18).
- **Gratisplanen** (kontrollerat 2026-12-29): 20 platser, 2 publika dataset, 10 000 dokument och bara
  rollerna Administrator och Viewer ([priser](https://www.sanity.io/pricing)).
- [x] CORS i båda projekten enligt tabellen i research R62 (T428, 2026-12-30), under API → CORS
      origins. Sajtens adress har inte *Allow credentials*, det har bara Studio och
      `http://localhost:3333`. Pröva med
      `curl -sD - -o /dev/null -H "Origin: https://djpiggvar.se"
      "https://f43iy1ga.api.sanity.io/v2025-02-19/data/query/production?query=1"`, som ska svara 200
      med `access-control-allow-origin`. En adress som saknas får 403. Testprojektet prövas på samma
      sätt, med `7r3tatui` och `https://test.djpiggvar.zappiamo.se`.
- Studio för testprojektet: `https://djpiggvar-test.sanity.studio`. Produktionens Studio:
  `https://djpiggvar.sanity.studio` (T118, ägarens beslut 2026-12-27). Namnen valdes vid den första
  driftsättningen och kan inte bytas utan en ny.
- [x] Studio och schemat för testprojektet är driftsatta (2026-12-29), med app-id
      `mctrwo6wjeqlmcc2mjd2ou5i`. Samma kommando driftsätter båda, i `cms/` och inloggad med
      `npx --no-install sanity login --provider google`:

      ```bash
      SANITY_STUDIO_PROJEKT_ID=7r3tatui SANITY_STUDIO_APP_ID=mctrwo6wjeqlmcc2mjd2ou5i \
        npx --no-install sanity deploy --no-auto-updates --schema-required
      ```

      Den första gången angavs i stället `--url djpiggvar-test --title "DJ Piggvar (test)"` utan
      app-id, som Sanity då skapade (T410).

      Studio kan också köras lokalt mot testprojektet: `SANITY_STUDIO_PROJEKT_ID=7r3tatui npx
      --no-install sanity dev` i `cms/`, på `http://localhost:3333`.

- [x] Studio och schemat för produktionen är driftsatta på `https://djpiggvar.sanity.studio`
      (T118, 2026-12-30), med app-id `ue4urwb3k78yo0yvu7g3izeg`. En ändring i `cms/` driftsätts med:

      ```bash
      SANITY_STUDIO_PROJEKT_ID=f43iy1ga SANITY_STUDIO_APP_ID=ue4urwb3k78yo0yvu7g3izeg \
        npx --no-install sanity deploy --no-auto-updates --schema-required
      ```

- [x] Produktionens innehåll är kopierat från testprojektet (T118, 2026-12-30), med `sanity dataset
      export` och `sanity dataset import --missing`: 42 dokument och 2 bilder, lika i båda projekten.
      Sajttesterna går igenom på bygget från produktionsprojektet. Mot ögonblicksbilden skiljer
      bara bildernas filnamn, datumen och att svaren i den strukturerade datan på
      Vanliga frågor har `<p>`-taggar.
- [x] Produktionen byggs från Sanity (T118, 2026-12-30). Ägaren har gått igenom innehållet med
      stickprov, och sajttesterna och Lighthouse går igenom på det. DJ Ture väntar: han är
      borttagen ur produktionsprojektet och finns kvar i testprojektet.
- [x] Webhooken *Publicera prod* i `djpiggvar` (T118, 2026-12-30). Den är skapad som webhooken för
      test nedan, men med token `sanity-webhook-produktion` och projektionen
      `{"ref": "main", "inputs": {"miljo": "produktion"}}`. Prövad med en publicering i Studio, som
      startade körningen 52708563690. Tokenen förnyas en gång per år (R19).
- [x] DJ Stig är inbjuden som redigerare med sitt konto på `zappiamo.com` (T118, 2026-12-30). DJ Ture
      bjuds in när han läggs in i produktionen (T419).
- [x] Repo-variablerna som `publicera.yml` läser (T114, T115, Settings → Secrets and variables →
      Actions → Variables): `SANITY_PROJEKT_ID_TEST` = `7r3tatui`, `SANITY_PROJEKT_ID_PRODUKTION`
      = `f43iy1ga`, `PUBLICERING_MOTTAGARE` (felmejlets mottagare, åtskilda med kommatecken) och
      `PUBLICERING_MOTTAGARE_TEST` = `success@simulator.amazonses.com`. Satta 2026-12-27 utom
      `SANITY_PROJEKT_ID_PRODUKTION`, som lades in 2026-12-30, och `PUBLICERING_MOTTAGARE` = `djpiggvar@zappiamo.se` (R19).
      Saknas `SANITY_PROJEKT_ID_PRODUKTION` hoppar produktionen och nattkörningen i
      `publicera.yml` över sig med ett meddelande, och `deploy.yml` bygger produktionen från
      ögonblicksbilden.
- [x] Webhooken mot `publicera.yml` med miljön `test` (T154, T159, research R19 punkt 2).
      Prövad med Studio på `https://djpiggvar-test.sanity.studio` 2026-12-30: ett ändrat DJ-namn
      syntes på testsajten efter 3 minuter och 4 sekunder. Så skapades den:
      1. GitHub → Settings → Developer settings → Fine-grained tokens → *Generate new token*:
         namn `sanity-webhook-test`, ägare Zappiamo-AB, bara repot `dj-piggvar`, behörigheten
         *Actions: Read and write* och inget annat, giltig i ett år. Spara den i 1Password.
      2. sanity.io/manage → `djpiggvar-test` → API → Webhooks → *Create webhook*:
         - URL `https://api.github.com/repos/Zappiamo-AB/dj-piggvar/actions/workflows/publicera.yml/dispatches`
         - Dataset `production`, Trigger on *Create*, *Update* och *Delete*, ingen filter,
           *Drafts* och *Versions* avstängda, så att bara publicerade ändringar startar den
         - Projection `{"ref": "main", "inputs": {"miljo": "test"}}`
         - HTTP method `POST`, API version den senaste
         - HTTP headers `Authorization: Bearer <tokenen>`, `Accept: application/vnd.github+json`
           och `X-GitHub-Api-Version: 2022-11-28`
      3. Publicera en ändring i testprojektets Studio och kontrollera att webhookens logg (*Attempts
         log*) visar svaret 204 och att en körning av *Publicering till test* startar.
         Tokenen förnyas en gång per år (R19).
      Felsökning: 401 med `Requires authentication` betyder att headern `Authorization` saknas
      eller inte börjar med `Bearer ` (GitHub läser inte en token utan prefix); `Bad credentials`
      betyder att tokenen är fel eller utgången; 404 att URL:en eller tokenens åtkomst till repot
      är fel. Prövad 2026-12-28: en publicering i Studio startade körningen 52262538210.
- [x] Produktionsprojektet `djpiggvar` (T104, 2027-01-01).

Testinnehållet laddas upp med `SANITY_PROJEKT_ID=7r3tatui SANITY_TEST_TOKEN=... uv run python
scripts/ladda_testinnehall.py`. Skriptet läser först testprojektet och skriver bara dokument som
saknas eller har ändrats, och skriver ut antalet skrivna och oförändrade (T403, research R19).
Varje skrivet dokument startar en körning av `publicera.yml`, så en uppladdning utan ändringar
startar ingen. Skriptet laddar också upp bilderna, den bredaste JPEG-varianten i
`static/bilder` (T383). Gamla testdokument tas bort med
`uv run python tests/sanity/klient.py stada`.

Bygget från Sanity (`--innehall sanity`) sparar innehållet det hämtade i `build/innehall/`, som
sajttesterna jämför med, och hämtar bilderna från Sanitys bild-API till `dist/bilder/` (T111,
T383, research R20). Bilderna sparas i bildcachen `build/bildcachen/`, som `actions/cache` i
`publicera.yml` sparar mellan körningarna med en nyckel per miljö. En tom cache gör bara att
bilderna hämtas igen. Bygget tar bort katalogerna i cachen som ingen bild i innehållet använder
längre (borttagna bilder och gamla beskärningar), så att cachen inte växer (T385). Raderna
`::warning::` i byggsteget säger att en bild är smalare än 1 200 px, att en logotyp är
lägre än 96 px eller att Sanity inte gav AVIF inom väntetiden, också när frågan efter AVIF
gav ett HTTP-fel, en tidsgräns eller ett nätverksfel. Bygget fortsätter då utan
AVIF-varianterna, och nästa körning försöker igen. En fråga efter WebP, JPEG eller PNG som ger
HTTP 5xx, 429, en tidsgräns eller ett nätverksfel (också en anslutning som stängs medan
svaret läses) görs om, högst 3 gånger med
5 s emellan. Fallerar den ändå, eller ger den 404 eller ett annat 4xx-fel, stoppas bygget med
bildens namn och felet (T387). Kör då *Publicera* igen.

### Säkerhetskopian (T117, research R24)

`sakerhetskopia.yml` exporterar varje natt datasetet `production` i `djpiggvar`, med utkast och
bilder, till en egen bucket. En kopia finns i omkring 92 dagar. **Uppgifter om en DJ som har tagits
bort i Sanity finns alltså kvar i kopiorna så länge.**

**Radera en DJ:s uppgifter i förtid,** i den här ordningen, så att det alltid finns en kopia:

1. Ta bort DJ:n, utkastet och bilderna i Sanity.
2. Starta *Säkerhetskopia* för hand och kontrollera att den nya filen finns i bucketen.
3. Ta bort de äldre kopiorna i S3-konsolen med *Show versions* påslaget, så att filerna raderas
   permanent. Utan det blir de bara gamla versioner.

- [x] Miljön `sakerhetskopia` i GitHub, som bara `main` får använda, och etiketten med samma namn
      (2026-12-29):

      ```bash
      R=repos/Zappiamo-AB/dj-piggvar
      gh api -X PUT $R/environments/sakerhetskopia --input - <<'EOF'
      {"deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
      EOF
      gh api -X POST $R/environments/sakerhetskopia/deployment-branch-policies -f name=main -f type=branch
      gh label create sakerhetskopia --description "Säkerhetskopian av innehållet fallerade"
      gh variable set SANITY_PROJEKT_ID --env sakerhetskopia --body f43iy1ga
      ```

- [x] Token med läsrätt (ägaren, 2026-12-29). Den behövs före merge, annars larmar den första nattkörningen.
      Skapa den på sanity.io/manage → `djpiggvar` → API → Tokens → *Add API token*, med namnet
      `github-sakerhetskopia`, giltig i ett år, rollen *Viewer* och valet *All documents, including
      drafts*, så att kopian får med utkasten. Spara den i 1Password och lägg in den med
      `gh secret set SANITY_LAS_TOKEN --env sakerhetskopia`, som frågar efter värdet. Den går ut
      2027-12-29. Förnya den före dess, annars fallerar kopieringen.
- [x] Efter driftsättningen av `DjPiggvarDrift` (2026-12-29): lägg in stackens utdata som variabler i miljön,
      `SAKERHETSKOPIA_ROLL_ARN` (utdata `SakerhetskopiaRollArn`) och `SAKERHETSKOPIA_BUCKET` (utdata
      `SakerhetskopiaBucketNamn`), med `gh variable set <namn> --env sakerhetskopia`.
- [x] Starta *Säkerhetskopia* för hand och kontrollera att filen finns i bucketen (2026-12-29).
- [x] Prova återställningen i testprojektet, enligt *Prova återställningen* nedan (2026-12-29).
- [x] En kopia med produktionens innehåll är kontrollerad innan redigerarna bjuds in (2026-12-30):
      42 publicerade dokument, ett utkast och 2 bilder. De publicerade dokumenten och bilderna är
      lika många som i Sanity.

**Larm:** fallerar jobbet öppnas en issue med etiketten `sakerhetskopia`. GitHub stänger av
schemalagda arbetsflöden i publika repon efter 60 dagar utan aktivitet, och då kommer inget larm.
Starta arbetsflödet igen under Actions om det händer.

**Återställ.** En import med `--replace` skriver över dokument med samma id. Dokument som har
tillkommit efter kopian finns kvar. Kopian har utkast och uppgifter om DJ:arna, så hämta den till en
katalog utanför repot och ta bort filen efteråt.

1. Lista kopiorna och hämta en, med ägarens inloggning i AWS (rollen i GitHub kan inte läsa):

   ```bash
   mkdir -p ~/sakerhetskopia
   aws s3 ls s3://<bucket>/production/ --profile zappiamo
   aws s3 cp s3://<bucket>/production/<fil>.tar.gz ~/sakerhetskopia/ --profile zappiamo
   ```

2. Importera i `cms/`, inloggad med `npx --no-install sanity login`:

   ```bash
   npx --no-install sanity datasets import ~/sakerhetskopia/<fil>.tar.gz \
     --dataset production --project f43iy1ga --replace
   ```

3. Kontrollera dokumenten och bilderna i Studio, och ta bort `~/sakerhetskopia`.

**Prova återställningen** i testprojektet. Datasetet där är publikt, så en kopia av
produktionen med utkast hör inte hemma i det. Provet görs därför med en export av testprojektet (`7r3tatui`), med samma
kommando som arbetsflödet, i `cms/` och inloggad i Sanity:

1. Exportera: `npx --no-install sanity datasets export production ~/sakerhetskopia/prov.tar.gz
   --project 7r3tatui`.
2. Ta bort en DJ med foto och ändra en text på en sida i Studio. Ta också bort fotot under *Media*
   eller med API:t, så att provet visar att bilden kommer tillbaka.
3. Importera `prov.tar.gz` som ovan, men med `--project 7r3tatui`. Kontrollera att DJ:n, fotot och
   texten är tillbaka.
4. Hämta också en kopia från bucketen och kontrollera med `tar -tzf` att den är hel, så att hela
   kedjan genom S3 är prövad.
5. Provet lägger tillbaka testprojektets eget innehåll, så inget behöver städas. Importeras i
   stället en kopia av produktionen ska dokumenten, utkasten och bilderna som bara finns där tas
   bort efteråt, eftersom testprojektets dataset är publikt. Ladda sedan upp testinnehållet igen
   med `scripts/ladda_testinnehall.py`.

Importen startar webhooken, så varje dokument kan starta en körning av `publicera.yml`.

## 11. Domänen djpiggvar.se (T421, T423)

Besluten och ordningen står i research R62. Domänen är registrerad hos Loopia, och zonen ligger
i Route 53 (stacken `DjPiggvarDoman`). **Byt inte namnservrar innan DNSSEC är avstängt och
DS-posten har löpt ut.** Annars slutar domänen fungera för många.

Före merge av PR:en för T420–T422:

- [x] Exekveringspolicyn med Route 53 (2026-12-30): `AWS_PROFILE=zappiamo scripts/skapa_exekveringspolicy.sh`.
      Bootstrap behöver inte göras om, eftersom rollen redan har policyn.

Lita inte på `dig @<server>` i stegen. På ägarens dator svarar en lokal resolver även när
servern inte finns (prövat 2026-12-30), så en gammal DS-post kan se ut att vara borta och tvärtom.
Fråga över HTTPS i stället.

Efter merge, i den här ordningen:

1. [x] Kontrollera att driftsättningen har skapat zonen, och läs namnservrarna (2026-12-30):

   ```sh
   aws cloudformation describe-stacks --stack-name DjPiggvarDoman --profile zappiamo \
     --region eu-north-1 --query "Stacks[0].Outputs"
   ```

2. [x] Lägg till aliaset `boka` på Google-gruppen djpiggvar i Google Admin (2026-12-30). Gruppen tar redan emot
       mejl utifrån, och den som svarar väljer mottagare (§7).
3. [x] Lägg till `djpiggvar.se` som domänalias i Google Workspace (admin.google.com → Account →
       Domains) med typen *User alias domain*. En *Secondary domain* ger inte grupperna någon
       adress på domänen automatiskt. Skriv hela TXT-värdet från Google under `google_verifiering` i `infra/cdk.json`
       och driftsätt. Klart 2026-12-30 med #245.
4. [x] Fråga Route 53 vad zonen svarar innan något byts. Kontrollera MX och TXT för
       `djpiggvar.se` och `bounce.djpiggvar.se`, TXT för `_dmarc.djpiggvar.se` och de tre
       CNAME-posterna för DKIM. TXT för `djpiggvar.se` ska ha
       både SPF och `google-site-verification`. Alla svarade rätt 2026-12-30.

   ```sh
   zon=$(aws route53 list-hosted-zones-by-name --dns-name djpiggvar.se --profile zappiamo \
     --query "HostedZones[0].Id" --output text)
   aws route53 test-dns-answer --hosted-zone-id "$zon" --record-name djpiggvar.se \
     --record-type MX --profile zappiamo
   ```

5. [x] Stäng av DNSSEC för djpiggvar.se hos Loopia (2026-12-30).
6. [x] Vänta tills båda svaren saknar `Answer`, och sedan minst postens TTL till (3600 sekunder
       2026-12-30). Posten var borta kl. 11.48, och ägaren valde att byta efter 45 minuter:

   ```sh
   curl -s "https://dns.google/resolve?name=djpiggvar.se&type=DS"
   curl -s -H "accept: application/dns-json" \
     "https://cloudflare-dns.com/dns-query?name=djpiggvar.se&type=DS"
   ```

7. [x] Byt namnservrarna hos Loopia till de fyra från steg 1. Kontrollera med samma kommandon och
       `type=NS`. Det kan ta upp till två dygn innan alla ser bytet. Bytet stod i `.se`-registret
       2026-12-30 kl. 12.32 (`whois -h whois.iis.se djpiggvar.se`) och syntes hos Google kl. 13.09.
8. [x] Verifiera domänen i Google Workspace (klart 2026-12-30), och kontrollera att SES-identiteten har DKIM och
       MAIL FROM `SUCCESS` (kommandot i §6, med `djpiggvar.se`). Klart 2026-12-31, utan omstart. SES
       fick gamla svar från Loopia i knappt ett dygn efter bytet, och MAIL FROM växlade under tiden
       mellan `SUCCESS` och `TEMPORARY_FAILURE`. SES letar efter posterna i
       72 timmar från merge. Har det gått längre är `FAILED` väntat, och då startas kontrollen om
       med samma värden som i stacken. Kommandona är inte prövade än. Kontrollera efteråt att
       DKIM-namnen är desamma som i zonen:

   ```sh
   aws sesv2 put-email-identity-mail-from-attributes --email-identity djpiggvar.se \
     --mail-from-domain bounce.djpiggvar.se --behavior-on-mx-failure USE_DEFAULT_VALUE \
     --profile zappiamo --region eu-north-1
   aws sesv2 put-email-identity-dkim-signing-attributes --email-identity djpiggvar.se \
     --signing-attributes-origin AWS_SES \
     --signing-attributes NextSigningKeyLength=RSA_2048_BIT \
     --profile zappiamo --region eu-north-1
   ```

9. [x] Skapa Googles DKIM-nyckel för djpiggvar.se i Workspace (Apps → Gmail → Authenticate email)
       och lägg den i zonen i en PR, under `google_dkim` i `infra/cdk.json`. Tryck på
       *Start authentication* hos Google när posten är driftsatt. Klart 2026-12-30: statusen är
       *Authenticating email with DKIM*. Tryck inte på *Generate new record*, då slutar nyckeln i
       zonen att stämma. Svaret ska ha hela nyckeln:

   ```sh
   curl -s "https://dns.google/resolve?name=google._domainkey.djpiggvar.se&type=TXT"
   ```

10. [x] Godkänn DMARC-rapporterna hos GoDaddy för zappiamo.com: TXT `djpiggvar.se._report._dmarc`
        med värdet `v=DMARC1`. Klart 2026-12-30.
11. [x] Skicka ett mejl utifrån till `boka@djpiggvar.se` och kontrollera att det kommer fram
        (klart 2026-12-30). En
        studs med `NoSuchUser` kommer från Google, och kan betyda att aliaset inte har slagit
        igenom än. Avsändaren byts inte (T430) förrän mejlet har kommit fram.

## 12. Trafikvakten och en attack (T454, US7)

Trafikvakten läser trafiken till produktionen och testmiljön var femte minut (research R63). Nivåerna
står i `config/trafikvakt.toml`.

### När du får ett mejl

| Mejl | Betyder | Gör så här |
|------|---------|------------|
| `MycketAnropPerTimme` eller `MycketBytesPerTimme` | Ovanligt mycket trafik. Sajten är öppen | Titta på trafiken i CloudFront, *Reports & analytics*. Beror den på något vi har gjort, till exempel många testkörningar, behövs inget |
| *Sajten är stängd* från vakten | En gräns för stopp är nådd. Båda sajterna är avstängda | *Öppna sajten igen* |
| `VaktenHarSlutat` | Vakten har inte kontrollerat trafiken på 30 minuter. Sajten är öppen men utan skydd | Läs vaktens logg i CloudWatch, eu-north-1. Ett sådant mejl kommer också när vakten driftsätts första gången |
| `djpiggvar-manadsbudget` | Månadens förbrukning har nått 80 % eller 100 % av 5 USD | Se vilken tjänst som kostar i Cost Explorer. Är det API Gateway eller Lambda: *Stryp API:t* |

### Öppna sajten igen

Driftsätt inte medan attacken pågår. En driftsättning som ändrar distributionen öppnar sajten och tar
bort en WAF som är kopplad för hand.

1. Logga in i AWS och öppna CloudFront. Produktionen är `E3I5ENTN4T7DEC` och testmiljön `E3C2Z1SA22HUIP`.
2. Vänta tills attacken bör vara över, till exempel till nästa dag. När sajten är stängd går det inte att
   se säkert i CloudFront om attacken pågår. Kan sajten inte vara stängd så länge finns nödåtgärden WAF
   sist i avsnittet.
3. Välj distributionen och *Enable*. Det tar några minuter innan den svarar.
4. Kontrollera `https://djpiggvar.se`. Vakten räknar bara trafiken efter att sajten öppnades. Fortsätter
   attacken stängs sajten igen.
5. Låt testmiljön vara stängd tills attacken är över. Driftsättningen kör röktesterna mot den, så den
   måste vara öppen före nästa merge.

### Stryp API:t

Anrop direkt mot API:t går förbi CloudFront, så vakten ser dem inte. API:t har ett tak på 20 anrop i
sekunden (R7). Räcker det inte: öppna API Gateway i eu-north-1, välj produktionens `HttpApi`, *Throttling*
och `$default`, och sänk till 1 anrop i sekunden. Prisförslag och förfrågningar kan då nekas för vanliga
besökare. Höj till 20, med toppen 40, när det är över.

### Utgiftsgränsen

Den finns inte än. Den kräver betalplanen och sätts till 20 USD i månaden i AWS Settings samma dag som
projektet uppgraderas, före 2027-06-12 (T453). När den nås pausar AWS hela projektet, också sajten, API:t
och mejlen. Öppna igen genom att höja gränsen i AWS Settings, *Billing*. Görs inget inom 90 dagar raderar
AWS projektets data. Gränsen räknar förbrukningen före krediterna.

### Valfri nödåtgärd: WAF under en attack

Skyddet är trafikvakten, och ingen WAF finns i vanlig drift. Det här är bara till för en attack som pågår
så länge att sajten inte kan vara stängd under tiden.

WAF stoppar varje IP-adress som skickar fler än 1 000 anrop på 5 minuter. En attack från många adresser
som var för sig håller sig under gränsen kommer igenom, men då stänger vakten sajten. Det är inte prövat
om vakten får stänga en sajt med WAF, så läs mejlet: står det att sajten är öppen, välj *Disable* själv.

Kostnad från 2027-02-01: 0,01 USD i timmen medan den är kopplad och 0,60 USD per miljon anrop. Före det
kostar en web ACL med en regel 6 USD i månaden, räknat per timme, tills den tas bort.

1. Öppna *WAF & Shield*, *Web ACLs* och välj *Global (CloudFront)*. Skapa `djpiggvar-attack` med
   standardåtgärden *Allow* och en *rate-based rule*: 1 000 anrop, 5 minuter (300 sekunder), *Source IP
   address* och åtgärden *Block*.
2. Öppna produktionens distribution i CloudFront, *Security*, *Edit*, *Enable security protections*,
   *Use existing WAF configuration* och välj `djpiggvar-attack`.
3. Öppna sajten enligt ovan.
4. När attacken är över: *Security*, *Edit*, *Disable AWS WAF protection*. Ta sedan bort web ACL:en.
   Anteckna i loggen nedan.

## Logg

| Datum | Steg | Vem | Anteckning |
|-------|------|-----|------------|
| 2026-12-12 | AWS CLI och profil `zappiamo` | Jonas | Konto 830393773877, eu-north-1 |
| 2026-12-12 | CDK-bootstrap eu-north-1 | Claude | Stacken CDKToolkit skapad |
| 2026-12-12 | Certifikat begärt i us-east-1 | Claude | Väntar på CNAME hos GoDaddy |
| 2026-12-12 | CNAME för validering hos GoDaddy | Jonas | Certifikatet utfärdat efter cirka 3 minuter |
| 2026-12-12 | Budget 5 USD skapad | Claude | Larm till djpiggvar@zappiamo.se |
| 2026-12-12 | CNAME djpiggvar hos GoDaddy | Jonas | https://djpiggvar.zappiamo.se svarar med certifikatet från ACM |
| 2026-12-12 | Första driftsättningen | Claude | Api, Site och Drift. Sajt och spårljus fungerar via CloudFront, API-svar 0,44 s med kall start. Telefon saknas (T098) |
| 2026-12-12 | Grenskydd på `main` | Claude | Tre CI-jobb krävs, gäller även administratörer |
| 2026-12-12 | CodeScene kopplat | Jonas | GitHub-appen, projekt och PR-integration med Clean Code Collective |
| 2026-12-12 | CodeScene i grenskyddet | Claude | *CodeScene Code Health Review (main)* krävs, första körningen grön på #23 |
| 2026-12-12 | `PROJEKT_TOKEN` i miljön `bocka-av` | Jonas | Fine-grained token för Framdrift på boarden (T173), går ut om ett år |
| 2026-12-12 | SSM-parametern `/djpiggvar/ursprungshemlighet` | Claude | T177. Direktanrop mot execute-api ger 403 i produktion |
| 2026-12-12 | Kall start mätt (T057) | Claude | 1,62 s i klienten vid kall start, 0,16–0,44 s varmt. SC-001 klaras inte vid kall start (T186), se §5 |
| 2026-12-13 | Ansökan om att lämna SES-sandlådan | Claude | Status PENDING. Ingen verifierad domän än, se §6 och T188 |
| 2026-12-13 | SES-produktionsåtkomst beviljad | AWS | Ärende 179712109400620 GRANTED, 50 000 mejl per dygn. Spärrlistan för BOUNCE och COMPLAINT är på |
| 2026-12-13 | SES-identiteten `zappiamo.se` | Claude | Skapad av `DjPiggvarDrift` vid driftsättningen av #50 (T188) |
| 2026-12-13 | DKIM-CNAME, MX och SPF för `bounce` hos GoDaddy | Jonas | T080. Kontrollerade mot ns71.domaincontrol.com. DKIM och MAIL FROM `SUCCESS` efter några minuter |
| 2026-12-13 | GitHub-appen `dj-piggvar-agent` | Jonas | T195. Installerad bara på `dj-piggvar`, utan rätt till arbetsflöden. Nyckeln och Claude-token i 1Password |
| 2026-12-13 | Rulesetet *main-godkannande* | Claude | T195. Ett godkännande krävs, administratören får gå förbi vid merge av en PR |
| 2026-12-13 | Statusen *Ägarens godkännande* som krav | Claude | T200. Krav i rulesetet *main*, första körningen grön på #55. Rulesetet *main-godkannande* borttaget |
| 2026-12-13 | Appen prövad med egen token | Claude | T195. #58 och #59: push, PR och CI fungerar, merge, arbetsflöde och eget godkännande nekas, statusen följer appens ändringar. Agentgranskningen på appens PR återstår |
| 2026-12-13 | Agentgranskning på appens PR | Claude | T195. Skrevs på #62 efter `allowed_bots` (#64) och sedan appen uppdaterat grenen mot `main` |
| 2026-12-13 | Certifikat för `test.djpiggvar` begärt i us-east-1 | Claude | T149. Väntar på CNAME hos GoDaddy |
| 2026-12-13 | CNAME för validering av `test.djpiggvar` hos GoDaddy | Jonas | T149. Certifikatet utfärdat efter någon minut |
| 2026-12-13 | Första driftsättningen via teststeget | Claude | #72 (T148, T150, T151). 7 min 25 s, varav 5 min 26 s för teststegets nya distribution. Röktesterna 5 av 5 |
| 2026-12-13 | CNAME `test.djpiggvar` hos GoDaddy | Jonas | T149. Kontrollerad mot ns71.domaincontrol.com. https://test.djpiggvar.zappiamo.se svarar med certifikatet från ACM, `noindex` och `robots.txt`. Röktesterna 5 av 5 mot adressen |
| 2026-12-17 | Testförfrågan i produktion (T081) | Jonas | DP-JHBSG5: inga mejl, `misslyckat` efter 10 försök. Felet syntes inte i loggen (T257) |
| 2026-12-18 | Testförfrågan i produktion (T081) | Jonas | DP-R1VMM1: `AccessDeniedException` trots `identity/*` (#126) |
| 2026-12-18 | Tillfällig IAM-roll för diagnos | Claude | SES felmeddelande: rått mejl kräver `ses:SendRawEmail`. Rollen borttagen samma timme |
| 2026-12-18 | Testförfrågan i produktion (T081) | Jonas | DP-7B35JF: båda mejlen skickade och mottagna efter #131 (T261) |
| 2026-12-18 | Städning efter T081 | Claude | Kön för misslyckade utskick tömd, DP-JHBSG5, DP-R1VMM1 och DP-7B35JF raderade ur tabellen |
| 2026-12-18 | Gruppens svarsinställning | Jonas | Svar på DJ-mejlet gick till gruppen, inte till besökaren. *Publicera svar till* ändrad till *En mottagare som avsändaren väljer*, ej prövad än |
| 2026-12-19 | Testförfrågan i produktion (T081) | Jonas | DP-2MSGKF: svaret på DJ-mejlet kom fram till besökaren. Testbokningarna raderade efteråt |
| 2026-12-22 | Push-ruleset prövat | Claude | T310. GitHub nekar push-ruleset för publika repon (R53 punkt 7). Inget skapades |
| 2026-12-22 | Rulesetet *main* delat | Claude | T310. *main-historik* (id 30198210) förbjuder borttagning och force-push utan undantag. *main* har bara kraven för en merge, med undantaget för deploy keys |
| 2026-12-22 | IAM-policyerna `djpiggvar-cdk-grans` och `djpiggvar-cdk-exekvering` | Claude | T310, steg 1 i §1. Skapade ur `infra/policyer/` (version v1), inte fastsatta någonstans än |
| 2026-12-22 | CDKToolkit med exekveringspolicyn | Ägaren | T310, steg 3 i §1, i konsolen efter två misslyckade försök med `cdk bootstrap` och AWS-verktyget (tillbakarullade). Exekveringsrollen har bara `djpiggvar-cdk-exekvering`, stacken ingen tjänsteroll |
| 2026-12-22 | Driftsättning med exekveringspolicyn | Claude | T310, steg 4 i §1. Körning 51039063777 (`workflow_dispatch`) grön i teststeget och produktionen, Lambdafunktionerna uppdaterade |
| 2026-12-22 | Prenumerationen på `djpiggvar-larm` | Claude och Jonas | T271. Skapad för hand med `Subscribe`, bekräftad i Google-gruppens moderering. Provmeddelandet kom fram direkt, se §4 och §7 |
| 2026-12-25 | Google-gruppen *Ekonomi* | Jonas | T141. `ekonomi@zappiamo.se` via domänaliaset, testmejl framme. Alias `faktura@zappiamo.se` gick inte, se §8 |
| 2026-12-25 | Search Console och Bing Webmaster Tools | Jonas | T100. Domänegenskapen `zappiamo.se` fanns redan, webbplatskartan inskickad, Bing importerad från Search Console, se §9 |
| 2026-12-27 | Boundaryn `djpiggvar-cdk-grans` version v3 | Claude | T116, ägarens ja. `cloudformation:DescribeStacks` tillagd ur `infra/policyer/grans.json`, så att publiceringen kan läsa sajtstackarnas utdata. Exekveringspolicyn oförändrad, ingen ny bootstrap |
| 2026-12-27 | Repo-variablerna för publiceringen | Claude | T114, T115, ägarens ja. `SANITY_PROJEKT_ID_TEST`, `PUBLICERING_MOTTAGARE_TEST` och `PUBLICERING_MOTTAGARE` med `gh variable set` |
| 2026-12-27 | Webhooken *Publicera testmiljön* i `djpiggvar-test` | Jonas | T154, T159. Finkornig token `sanity-webhook-test` med bara *Actions: Read and write*, i 1Password. Svaret 204 prövas efter merge av #216 |
| 2026-12-28 | Webhooken prövad och rättad | Jonas | T159, T383. Svaret var 401 tills `Bearer ` lades till före tokenen i headern. Därefter startade en publicering i Studio (lokalt) körningen 52262538210 |
| 2026-12-29 | GitHub-miljön `sakerhetskopia` | Claude | T117, ägarens ja. Bara `main`, variabeln `SANITY_PROJEKT_ID` och etiketten `sakerhetskopia`. Token och utdata från `DjPiggvarDrift` återstår |
| 2026-12-29 | Första säkerhetskopian | Claude | T117. Körningen 52611988565 lade `production/2026-12-29-52611988565-1.tar.gz` i bucketen. Arkivet är helt men har inga dokument, eftersom produktionen är tom till T118 |
| 2026-12-29 | Återställningen prövad i `djpiggvar-test` | Claude, Jonas | T117, ägarens ja. DJ Stig, fotot och ett utkast togs bort och en ingress ändrades. Efter importen med `--replace` var alla 43 dokument och båda bilderna lika med exporten, utom `_rev` och `_updatedAt`. Provets utkast och filer är borttagna |
| 2026-12-29 | Studio och schemat för `djpiggvar-test` | Claude | T154, ägarens ja. `https://djpiggvar-test.sanity.studio` svarar. Inloggningen och en publicering därifrån provas av ägaren |
| 2026-12-30 | Testbokning i produktion raderad | Claude | Ägarens testbokning DP-59VRCV. Förfrågan och dubblettnyckeln raderade ur tabellen `djpiggvar`, båda mejlen var skickade |
| 2026-12-30 | DJ Ture borttagen ur produktionens Sanity | Claude | T118, ägarens beslut att han väntar. Han finns kvar i testprojektet `7r3tatui` |
| 2026-12-30 | Båda Studiorna driftsatta igen | Claude | T118, T412. Regeln för för långa och dubbla DJ-namn. Den är inte provad inloggad i Studio |
| 2026-12-30 | Webhooken *Publicera prod* i `djpiggvar` | Jonas | T118. Finkornig token `sanity-webhook-produktion` med bara *Actions: Read and write*, i ett år. En publicering i Studio startade körningen 52708563690, som hoppade över sig eftersom variabeln saknades |
| 2026-12-30 | Produktionen byter till innehållet i Sanity | Claude | T118, ägarens ja. `SANITY_PROJEKT_ID_PRODUKTION` = `f43iy1ga`, körningen 52709725072. Den enda ändrade texten är tillvalet discoljus, som ägaren hade ändrat i Studio. Röktesterna gröna mot produktionen |
| 2026-12-30 | Säkerhetskopian med innehåll kontrollerad | Claude | T118. Körningen 52709730073, `production/2026-12-30-52709730073-1.tar.gz`: 42 publicerade dokument, ett utkast och 2 bilder |
| 2026-12-30 | DJ Stig inbjuden till `djpiggvar` i Sanity | Jonas | T118. Kontot på `zappiamo.com`, enligt `docs/redigerare.md` |
| 2026-12-30 | Gruppaliaset `faktura@zappiamo.se` | Jonas | Testmejl utifrån kom fram via gruppen Ekonomi. Rättar raden från 2026-12-25, se §8 |
| 2026-12-30 | Exekveringspolicyn med Route 53 | Jonas | T421, T423. `djpiggvar-cdk-exekvering` v2, samma innehåll som `infra/policyer/exekvering.json`. Kontrollerat i AWS |
| 2026-12-30 | Zonen djpiggvar.se skapad | Claude | T422, T423. Körningen 52728844980. Route 53 svarar rätt för alla poster (`test-dns-answer`). Namnservrarna är inte bytta än |
| 2026-12-30 | Gruppaliaset `boka` på djpiggvar | Jonas | T423. `boka@zappiamo.com` tar emot mejl. `boka@zappiamo.se` studsade samma dag, väntas följa med senare som `faktura` |
| 2026-12-30 | DNSSEC avstängt hos Loopia | Jonas | T423. DS-posten fanns kvar i `.se` kl. 11.33 |
| 2026-12-30 | Domänen djpiggvar.se tillagd i Google Workspace | Jonas | T423. Inte verifierad än, det görs efter bytet av namnservrar. TXT-värdet driftsätts med #245 |
| 2026-12-30 | Certifikatet för de tre namnen begärt i us-east-1 | Claude | T433. `djpiggvar.zappiamo.se` validerades direkt av posten hos GoDaddy. De två andra väntar på posterna i zonen |
| 2026-12-30 | Namnservrarna för djpiggvar.se bytta till Route 53 | Jonas | T423. I `.se`-registret kl. 12.32, hos Google kl. 13.09. DNSSEC är av |
| 2026-12-30 | DMARC-rapporterna för djpiggvar.se godkända | Jonas | T423. TXT hos GoDaddy för zappiamo.com, syns hos Google och Cloudflare |
| 2026-12-30 | Domänen djpiggvar.se verifierad i Google Workspace | Jonas | T423. Typen är *User alias domain*. SES hade då MAIL FROM `SUCCESS` och DKIM `PENDING` |
| 2026-12-30 | Mejl till `boka@djpiggvar.se` | Jonas | T423. Testmejl utifrån kom fram |
| 2026-12-30 | Certifikatet för de tre namnen utfärdat | Claude | T433. `ISSUED` kl. 13.41, sex minuter efter mergen av #246 |
| 2026-12-30 | Sajten svarar på djpiggvar.se, www.djpiggvar.se och djpiggvar.zappiamo.se | Claude | T425, US6-1. Körningen 52762369784. Röktesterna gick igenom mot alla tre namnen kl. 14.56. Det gamla certifikatet finns kvar men används inte |
| 2026-12-30 | Googles DKIM för djpiggvar.se påslagen | Jonas | T423. Nyckeln i DNS är densamma som i Google Admin. Statusen är *Authenticating email with DKIM* |
| 2026-12-30 | Tokens i båda Sanity-projekten genomgångna | Jonas | #250. Behörighet, giltighetstid, beskrivning och sidan Security. Inget byttes. Förnyas i december 2027, se §10 |
| 2026-12-30 | `https://djpiggvar.se` är sajtens adress | Claude | T427. Körningen 52822095523. 13 röktester gröna mot produktionen, också 301 från de två gamla namnen med oförändrad frågesträng. IndexNow svarade 202 för 17 sidor, 0 nya omdirigeringar |
| 2026-12-30 | Search Console och Bing Webmaster Tools för djpiggvar.se | Jonas | T428. Egenskapen, webbplatskartan, adressändringen och importen till Bing, se §9 |
| 2026-12-30 | Länkarna till sajten på andra ställen bytta | Jonas | T428. Till `https://djpiggvar.se` |
| 2026-12-30 | CORS i båda Sanity-projekten | Jonas | T428. Kontrollerat med `curl`: sajtens adress svarar 200 utan inloggningsuppgifter, en okänd adress 403 |
| 2026-12-31 | SES har godkänt djpiggvar.se | Claude | T423. DKIM `SUCCESS` kl. 12.04 och MAIL FROM `SUCCESS`. DKIM-namnen är desamma som i zonen. Identiteten får skicka mejl |
| 2026-12-31 | Mejlen skickas från och till `boka@djpiggvar.se` | Claude | T430. Körningen 52954980135. Mejl-Lambdan i båda stegen och driftsättningsrollen får bara skicka från adressen via identiteten `djpiggvar.se`. Identiteten `zappiamo.se` är kvar. Startsidan och Kontakt visar den nya adressen |
| 2026-12-31 | Kön för misslyckade utskick i testmiljön tömd | Claude | Ägarens ja. DP-RF9989 och DP-4FN7Y8 från 2026-12-30 gick inte iväg, eftersom `https://djpiggvar.se/bokningsvillkor.json` inte svarade med JSON (`VillkorEjLasbart`). Troligen gick anropet till Loopias parkeringssida (inte bekräftat). Ägaren fick larmet `KonInteTom`, som gick tillbaka till OK efter tömningen |
| 2026-12-31 | Provförfrågan i produktion efter bytet av avsändare | Jonas | T431, US6-6. DP-2ZWC6S: båda mejlen framme, DKIM, SPF och DMARC `pass` för djpiggvar.se. Svaret på bekräftelsen, på ett äldre mejl till `djpiggvar@zappiamo.se` och på DJ-mejlet kom fram. Avsändarens namn saknades (T435) |
| 2026-12-31 | Städning efter T431 | Claude | Ägarens ja. DP-2ZWC6S och dubblettnyckeln raderade ur tabellen `djpiggvar` |
| 2026-12-31 | Tillfällig IAM-roll `djpiggvar-prov-ses` | Claude | T435, ägarens ja. Samma SES-sats som mejl-Lambdan i testmiljön, prövad mot SES-simulatorn. `DJ Piggvar <boka@djpiggvar.se>` och `DJ Piggvar webbplats <boka@djpiggvar.se>` godkändes och `DJ Piggvar <annan@djpiggvar.se>` nekades, så `ses:FromAddress` jämför bara adressen. Rollen borttagen direkt efteråt |
| 2026-12-31 | Avsändarens namn i produktion | Claude | T435. Körningen 52972866274. DP-3NTFX5: `DJ Piggvar <boka@djpiggvar.se>` i bekräftelsen och `DJ Piggvar webbplats <boka@djpiggvar.se>` i DJ-mejlet, enligt mejlens källa. DKIM, SPF och DMARC `pass`. T431 är därmed klar |
| 2026-12-31 | Städning efter T435 | Claude | Ägarens ja. DP-3NTFX5 med dubblettnyckeln och DP-F8J4HT raderade ur tabellen `djpiggvar` |
| 2026-12-31 | SES-identiteten `zappiamo.se` tas bort | Claude | T436, ägarens beslut. Ingen av kontots 26 roller får skicka via den. Den försvinner vid driftsättningen av PR:en |
| 2026-12-31 | Den gamla identitetens fem poster borttagna hos GoDaddy | Jonas | T436. Claude kontrollerade mot ns71.domaincontrol.com: de tre DKIM-CNAME och MX och TXT för `bounce` är borta. Företagets MX, SPF, DKIM och DMARC, CNAME för `djpiggvar` och `test.djpiggvar` och certifikatens två valideringsposter finns kvar |
| 2027-01-01 | Kontrollen av redigeringen i produktion avslutad | Jonas, Claude | T120. US4-6 kontrolleras inte, ägarens beslut: Sanity ansvarar för sin inloggning. Publiceringen inom 10 minuter är inte följd hela vägen från Studio i produktionen, men delarna är prövade 2026-12-30: webhooken startade körningen 52708563690 från Studio, som hoppade över publiceringen eftersom variabeln saknades, och körningen 52709725072, som Claude startade vid bytet till Sanity, publicerade på knappt 4 minuter (körningens tid). Hela vägen prövas mot testmiljön av T159 |
| 2027-01-01 | Omdirigeringarna i KeyValueStore behöver inte flyttas | Claude | T450, före merge. Nycklarna gick inte att läsa med AWS-verktyget, så loggarna från *Driftsätt* och *Publicera* sedan 2026-12-26 är genomgångna. Produktionen har inte fått någon omdirigering. Testmiljön har fått sju, alla för tillfälliga sidor från testerna mot Sanity (`/dj/test-…-publicerad/`) |
| 2027-01-01 | Budgeten räknar förbrukningen före krediterna | Claude | T450, ägarens ja. `scripts/skapa_budget.sh` mot `djpiggvar-manadsbudget`. Utfallet för januari gick från 0 till 0,52 USD. Gränserna och mejladressen är oförändrade |
| 2027-01-01 | Sajtstackarna klarar planen Free | Claude | T450, #266. Körningen 53197677721, röktesterna gröna i båda stegen. Huvudena stämmer med kontraktet, `/omdirigeringar.json` svarar 404 och de två KeyValueStore är borttagna. Testmiljön: 120 av 130 prisförslag med påhittade IP-adresser släpptes igenom och 10 fick 429. Testet mot Sanity (körningen 53199258853) avpublicerade en DJ, och sidan svarade 301 till `/om-oss/`. Gränsen och omdirigeringen är inte prövade i produktionen |
| 2027-01-01 | Certifikat för `djpiggvar.se` och `www.djpiggvar.se` utfärdat i us-east-1 | Claude | T451, ägarens ja. Validerades av posterna i zonen på under en minut |
| 2027-01-01 | Gränsen per avsändare prövad i produktionen | Claude | T450, ägarens ja. 117 av 130 prisförslag med påhittade IP-adresser släpptes igenom och 13 fick 429. Ägaren har beslutat att provet av omdirigeringen i testmiljön räcker |
| 2027-01-01 | `djpiggvar.zappiamo.se` nedlagd | Claude, Jonas | T451, #268. Körningen 53207225868, röktesterna gröna i båda stegen. Ägaren tog bort de två posterna hos GoDaddy. Certifikaten `01ccb8c3-…` och `ace43e21-…` är borttagna ur ACM |
| 2027-01-01 | Boundaryn `djpiggvar-cdk-grans` version v5 och `djpiggvar-cdk-exekvering` version v3 | Claude | T451, ägarens ja. Rättigheterna till KeyValueStore är borta. Exekveringspolicyns innehåll är oförändrat, så ingen ny bootstrap behövs |
| 2027-01-02 | Strukturerad data i Rich Results Test och validator.schema.org | Claude | T137, SC-006. 11 sidor i två verktyg, körda i ägarens Chrome: 0 fel, se §9 |
| 2027-01-02 | Boundaryn `djpiggvar-cdk-grans` version v6 och `djpiggvar-cdk-exekvering` version v4 | Claude | T458, ägarens ja, före merge av #269. Rättigheterna för trafikvakten. Ingen ny bootstrap behövs |
| 2027-01-02 | Trafikvakten driftsatt | Claude | #269, körningen 53269631292. Larmet `VaktenHarSlutat` gick 08.06 UTC, innan vakten hade kört första gången, och mejlet kom fram. Larmet gick tillbaka till OK 08.13 |
| 2027-01-02 | Stoppet prövat i testmiljön | Claude, Jonas | T454, ägarens ja. Vakten ställdes tillfälligt om till att bara bevaka testmiljön, genom att produktionens id togs bort ur miljövariabeln `DJPIGGVAR_DISTRIBUTIONER` på Lambdan. Den är tillbaka som CDK skapade den. 54 200 anrop till `robots.txt` från 10.04 UTC. Vakten räknade 54 287 anrop och stängde testmiljön 10.07. Ägaren fick mejlet om stoppet och larmet `MycketAnropPerTimme`. Testmiljön öppnades 10.08, svarade till och från medan CloudFront spred ändringen och stadigt från 10.11, och förblev öppen under de två följande kontrollerna. Produktionen var uppe hela tiden, och vakten bevakar båda sajterna igen |
| 2027-01-02 | Budgetmejlet under prövning | Claude | T454, ägarens ja. Gränsen i `djpiggvar-manadsbudget` är tillfälligt 0,50 USD i stället för 5. Utfallet är 0,556 USD och båda larmen har löst ut i AWS, men inget mejl har kommit fram än. Gränsen ska tillbaka till 5 USD |
