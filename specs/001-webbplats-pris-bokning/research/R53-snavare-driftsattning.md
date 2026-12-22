# R53. Snävare behörigheter för driftsättningen (beslut 2026-12-22)

[Tillbaka till indexet](../research.md)

Säkerhetsgenomgången 2026-12-21 (spec 002, research R46) gav uppgiften T310. CloudFormation
driftsätter stackarna med CDK:s exekveringsroll, som efter en vanlig bootstrap har fulla
rättigheter i AWS-projektet. Rulesetet `main` släpper förbi deploy keys för alla regler,
eftersom *Bocka av* pushar till `main` med en deploy key (research R33). Besluten är ägarens
(2026-12-22).

1. **Exekveringsrollen får bara de tjänster som stackarna använder.** Policyn står i
   `infra/policyer/exekvering.json` och skapas med `scripts/skapa_exekveringspolicy.sh`, som
   ägaren kör. Rollen förvaltar alltså inte sin egen policy. Bootstrap görs om med
   `--cloudformation-execution-policies` efter merge (`docs/drift.md`).
2. **Varje roll som appen skapar får en permissions boundary**, policyn
   `djpiggvar-cdk-grans` i `infra/policyer/grans.json`. Exekveringsrollen får skapa och ändra
   roller bara när de har den boundaryn, och får inte ändra eller ta bort de två policyerna
   eller ta bort en boundary. En policy som bara räknar upp tjänsterna räcker inte, eftersom
   rätten att skapa roller annars ger alla andra rättigheter.
3. **Ordningen** (`docs/drift.md` §1). Ägaren kör skriptet före merge, eftersom boundaryn
   måste finnas innan en roll kan få den. Boundaryn läggs på rollerna i PR:en och driftsätts
   medan exekveringsrollen har sina gamla rättigheter. Efter merge görs bootstrap om med
   policyn, och en driftsättning prövar den. Fallerar den görs bootstrap om utan
   `--cloudformation-execution-policies`, och rollen har då sina gamla rättigheter igen.
   Rollerna som exekveringsrollen får ändra är avgränsade till appens namn (`DjPiggvar*` och
   `djpiggvar-*`), så att den inte kan ändra andra roller i projektet.
4. **Testerna fångar en ny tjänst.** `tests/infra/` kontrollerar att varje roll i syntesen
   har boundaryn och att varje resurstyp i syntesen hör till en tjänst som
   exekveringspolicyn tillåter. En ny tjänst i en stack fäller då CI i stället för
   driftsättningen.
5. **Rulesetet delas i två.** Ett ruleset utan undantag förbjuder att `main` tas bort eller
   skrivs om (`deletion`, `non_fast_forward`). Undantaget för deploy keys gäller bara
   rulesetet med kravet på PR och kontroller. Ett undantag kan inte gälla en enskild deploy
   key, bara alla, så repot har bara nyckeln för *Bocka av*.
6. **En kontroll av historiken på `main`.** En commit på `main` som inte är mergen av en PR
   får bara ändra `specs/*/tasks.md` och `docs/matt/historik.json`, de filer som *Bocka av*
   skriver. Kontrollen körs efter varje push till `main` och på schema, eftersom en commit
   med `[skip ci]` inte startar några körningar vid push. Den går igenom de senaste
   commitarna på `main` räknat i antal, inte i dygn, eftersom en commits datum sätts av den
   som skriver den. En commit räknas som mergen av en PR när GitHubs API visar en PR mot
   `main` som är mergad, har commiten som `merge_commit_sha` och inte har den som sin egen
   senaste commit (`head.sha`), och commiten dessutom är verifierad med `web-flow` som
   committer. En merge i webben skapar alltid en ny commit. Signaturen visar bara att GitHub
   skapade commiten, inte hur den kom till `main`: en commit som redigerats i webben i en fork
   och pushats direkt är också signerad, men är då PR:ens egen commit (agentgranskningen av
   PR #172). Filerna räknas mot första föräldern, så en mergecommit kommer inte förbi
   (förgranskningen av PR #172). Kontrollen upptäcker en otillåten commit men hindrar den
   inte.
7. **Push-ruleset prövades och går inte** (2026-12-22): GitHub svarar
   `Source public repos cannot have push rules` för ett publikt repo. Ett ruleset kan alltså
   inte begränsa vilka filer en push får ändra.
