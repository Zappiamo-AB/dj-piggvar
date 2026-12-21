# R46. Säkerhetsgenomgången av det publika repot (beslut 2026-12-21)

Repot är publikt. Genomgången 2026-12-21 gick igenom arbetsflödena i `.github/`, repots
inställningar, OIDC-rollen, boknings-API:t, historiken och texterna på GitHub. Ingen hemlighet
har läckt, och ingen väg från en utomstående PR leder till AWS eller till hemligheterna i CI.
Uppgifterna T308–T316 kom ur den. Här står besluten som rör arbetsflödena. Besluten om
driftsättningens behörigheter (T310) och taket för mejl (T311) står i spec 001 när de tas.

## Beslut

1. **Granskaren i CI får jobbets token (T312).** `anthropics/claude-code-action` byter annars
   jobbets OIDC-token mot en token för Claude-appen, och den har appens rätter i repot, inte
   de som står i arbetsflödets `permissions:`. Loggen från en granskning säger
   `Using GITHUB_TOKEN from OIDC`. Med `github_token: ${{ github.token }}` använder action:en
   jobbets token: läsning, och skrivrätt bara till PR:ens kommentarer. Då behövs inte
   `id-token: write`. Det rättar också en uppgift i R34, som säger att granskarens token "bara
   har de rätter som jobbet har".
   - *Följd*: granskningen postas av `github-actions[bot]` i stället för `claude[bot]`.
     Sessionen som skrev PR:en hittar granskningen genom jobbet `granska` och kommentarens
     innehåll, inte genom avsändaren.
   - *Följd*: granskningen och kommentaren med måtten har nu samma avsändare. Måttens
     kommentar hittas på avsändaren och en markör (T294), så en granskning som citerar
     markören ordagrant kan skrivas över av måtten. Risken är liten, eftersom måttens
     kommentar normalt finns sedan utkastet och den första träffen vinner. T317 gör
     träffen snävare (förgranskningen av #156, förslag 2): bara en kommentar som börjar med
     markören räknas (spec 002 US5 scenario 21).
   - *Alternativ som avfärdades*: att begränsa Claude-appens rätter. De sätts av appen och
     gäller alla som har installerat den.
2. **CDK-klienten och Lambdans beroenden är låsta (T313).** `npx --yes aws-cdk@2` hämtade den
   senaste klienten från npm vid varje driftsättning, i ett jobb som är inloggat i AWS. Det är
   samma risk som T308 tog bort för actions. `aws-cdk` blir ett utvecklingsberoende med exakt
   version, låst med kontrollsumma i `package-lock.json`, och körs med `npx --no-install cdk`.
   - *Motivering av beroendet* (konstitutionen, *Beroenden*): `aws-cdk` användes redan, men
     utan att stå i `package.json`. Det körs bara lokalt och i CI, aldrig i produktionen.
   - `scripts/paketera_lambda.sh` behåller hasharna från `uv.lock`, så att `uv pip install`
     kontrollerar varje paket som hamnar i Lambdan.
   - Dependabot föreslår nya versioner för `github-actions`, `npm` och `uv`, en PR per
     ekosystem och vecka. `cooldown` gör att en version måste ha funnits några dagar innan
     den föreslås, eftersom ett kapat paket oftast upptäcks inom den tiden.
     Säkerhetsuppdateringar väntar inte.
     Reglerna för Dependabots PR:er står i R45, och samma undantag gäller PR:erna för `npm`
     och `uv` (ägarens beslut 2026-12-21, R45 punkt 4).
3. **Jobbens token sparas inte i utcheckningen (T314), och jobben som kör PR:ens kod ska inte
   ha skrivrätter (T316).** `granskning.yml` och jobbet `tackning` kör kod från PR:ens gren
   med en token som får skriva kommentarer, och i `granskning.yml` också till grenar. En PR
   från en fork får bara en token som läser, så det gäller grenar i repot, alltså en autonom
   sessions kod. T314 är städning: `persist-credentials: false` i `ci.yml`, som T295 gjorde
   för agentgranskningen. Det stänger inte vägen, eftersom senare steg i samma jobb ändå får
   token i miljön. T316 delar jobben (R48 punkt 4).
   - *Följd för T309*: text från `github-actions[bot]` kan komma från en PR:s kod och ska inte
     räknas som betrodd bara för avsändarens skull. Den räknas som betrodd bara med en känd
     markör (R48 punkt 1).
4. **En kanal för säkerhetshål (T315).** GitHubs privata sårbarhetsrapportering är påslagen,
   och `SECURITY.md` pekar dit. Interaktionsgränsen (T309) stänger issues för utomstående, så
   utan den fanns ingen väg att rapportera ett hål utan att publicera det.

## Inställningar som ändrades 2026-12-21

Hemlighetsskanning med push-skydd, Dependabots varningar och säkerhetsuppdateringar, privat
sårbarhetsrapportering, godkännande för alla externa bidragsgivares arbetsflöden och
interaktionsgränsen till 2027-06-21. Wikin är avstängd. När T308 är mergad kräver repot att
actions är fästa med SHA.

## Utfall

- T312, prövat 2026-12-21 vid agentgranskningen av #156 (commit ae64b3d): loggen säger
  `Using provided GITHUB_TOKEN for authentication` i stället för `Using GITHUB_TOKEN from
  OIDC`, granskningen postades av `github-actions[bot]`, och granskaren nekades inget
  verktyg (`permission_denials_count: 0`). `gh pr checks` och `gh pr comment` fungerade med
  jobbets rätter. Granskningen gav inga radkommentarer, så verktyget för dem är inte prövat
  med jobbets token.
