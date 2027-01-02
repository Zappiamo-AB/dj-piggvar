# R45. Dependabots PR:er för actions (beslut 2026-12-21)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: T308 fäster varje extern action i `.github/` med commitens SHA och taggen i en
kommentar, så att en flyttad tagg inte byter koden som körs med jobbens behörigheter. Utan
uppdateringar blir SHA:erna gamla, så `.github/dependabot.yml` låter Dependabot föreslå nya
SHA:er varje vecka för `/` och för den sammansatta actionen `.github/actions/playwright`.
`tests/unit/test_actions_fasta_med_sha.py` fäller en action som inte är fäst.
Förgranskningen av #154 påpekade att arbetssättet inte sade något om PR:er från
`dependabot[bot]`: de saknar task-id och `Refs #n`, och de får ingen agentgranskning.

**Beslut** (ägarens ja 2026-12-21):

1. **Undantag från kravet på task-id.** Dependabots PR:er behöver inget task-id, ingen
   `Refs #n` och ingen rad `Klara uppgifter`.
2. **Ägaren granskar.** Dependabot når inte `CLAUDE_CODE_OAUTH_TOKEN`, så jobbet `granska`
   hoppar över PR:en. Ägaren läser ändringsloggen för den nya versionen och godkänner PR:en.
   När Dependabot startar ett arbetsflöde får det en token som bara får läsa. *Ägarens
   godkännande* kan därför inte sätta sin status när PR:en öppnas, och statusen saknas tills
   ägarens granskning startar kontrollen. Steget i `ci.yml` som skriver kommentaren med måtten
   hoppas över för `dependabot[bot]`, så att jobbet *Täckning, kravmatris och måtten i PR:en*,
   som krävs för merge, inte blir rött av att kommentaren nekas. Jobbet `underlag` i
   `granskning.yml` kan också nekas, men det krävs inte för merge (agentgranskningen av #154).
   *Ändrat 2027-01-02 (T465, research R66 punkt 2)*: `underlag` hoppas över för Dependabot och
   för forkar, i både `ci.yml` och `granskning.yml`, så att CI inte blir röd.
3. **Samma huvudversion mergas, en ny huvudversion hör till en uppgift.** En ny SHA inom samma
   huvudversion (till exempel v4.2 till v4.3) mergas när CI är grön och ägaren har godkänt. En
   ny huvudversion (till exempel `actions/checkout` v4 till v6) görs i en egen PR för en
   uppgift (den första var T248, actions på Node.js 24). Dependabot föreslår därför inte nya huvudversioner (`ignore` med
   `version-update:semver-major` i `.github/dependabot.yml`, agentgranskningen av #154).
4. **Samma undantag för `npm` och `uv`** (ägarens beslut 2026-12-21, T313, research R46
   punkt 2). Dependabot föreslår också nya versioner av paketen i `package-lock.json` och
   `uv.lock`, en PR per ekosystem och vecka. Punkt 1–3 gäller dem på samma sätt: inget
   task-id, ägaren läser ändringsloggarna och godkänner, och nya huvudversioner föreslås
   inte, utan görs i en egen PR för en uppgift.

**Alternativ som övervägdes**: att låta Dependabot följa samma regler som andra PR:er
avböjdes, eftersom den inte kan skriva task-id. Att stänga av versionsuppdateringarna och
uppdatera SHA:erna för hand avböjdes, eftersom en gammal SHA då missar säkerhetsrättelser.
