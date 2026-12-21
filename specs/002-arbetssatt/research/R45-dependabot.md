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
   *Ägarens godkännande* är röd till dess.
3. **Samma huvudversion mergas, en ny huvudversion hör till en uppgift.** En ny SHA inom samma
   huvudversion (till exempel v4.2 till v4.3) mergas när CI är grön och ägaren har godkänt. En
   ny huvudversion (till exempel `actions/checkout` v4 till v6) görs i en egen PR för en
   uppgift, i dag T248. Dependabots PR stängs då med en hänvisning till den uppgiften.

**Alternativ som övervägdes**: att låta Dependabot följa samma regler som andra PR:er
avböjdes, eftersom den inte kan skriva task-id. Att stänga av versionsuppdateringarna och
uppdatera SHA:erna för hand avböjdes, eftersom en gammal SHA då missar säkerhetsrättelser.
