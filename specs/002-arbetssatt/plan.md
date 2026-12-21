# Implementation Plan: Arbetssättet för specdriven agentisk utveckling

**Branch**: `002-arbetssatt` | **Date**: 2026-12-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-arbetssatt/spec.md`

> **Status**: Planen är kontrollerad mot constitution 2.6.0 (2026-12-13).

## Summary

Spec 002 samlar arbetssättet: granskning med frisk kontext, parallella sessioner, autonoma
sessioner i en sandlåda, huvudagent och subagenter, och arbetsflödet kring en PR. Det mesta är
byggt och flyttades hit från spec 001 (research R37 punkt 3). Det nya i revision 1 är user
story 3: vertikala PR:er, efterarbete utan meddelande från ägaren och unika uppgifts-id i hela
repot. Revision 2 lägger till user story 4: en arkitekturgrind med deterministiska mått och
en baslinje som spärrhake (research R42). Revision 3 lägger till user story 5: testtäckning
i underprocesser, i `scripts/` och i TypeScript, en spärrhake på den totala täckningen och en
matris över scenarier, FR-krav och tester (research R43).

Detaljer och alternativ står i [research.md](./research.md), ett beslut per fil.

## Technical Context

**Language/Version**: Python 3.13 för skripten i `scripts/`, bara standardbiblioteket där
arbetsflödena kör dem utan `uv sync` (R33). Bash i `agent/`.
**Primary Dependencies**: GitHub Actions, `gh`, Claude Code (agenter, hooks, skills),
CodeScene-MCP:n, nono (sandlådan, R34), 1Password CLI. Lägsta versioner på datorn (R44):
nono 0.84.0 (starten stannar i `scripts/agentstart.py` om den är äldre och varnar om den är nyare än den
prövade), uv enligt `required-version` i `pyproject.toml` (samma version i CI), Node.js 22,
1Password CLI 2.44.0, Claude Code 2.1.352 och `cs-mcp` 1.5.28. Python 3.13 med
`.python-version` (R43 punkt 15). Skript som körs med datorns `/usr/bin/python3` ska
fungera med 3.9.
**Storage**: Filer i repot (`specs/*/tasks.md`), GitHubs issues, etiketter och projektboard.
**Testing**: pytest i `tests/unit/` för skripten och hookarna, och i `tests/arkitektur/` för
arkitekturgrinden. coverage.py (genom pytest-cov) för täckningen, med underprocesser och
dynamiska kontexter (R43).
**Target Platform**: Ägarens Mac (sessioner och sandlådan) och GitHub Actions (`ubuntu-latest`).
**Project Type**: Verktyg och arbetsflöden kring repot, ingen del av webbplatsen.
**Constraints**: Inga hemligheter i repot. CI når AWS via OIDC och organisationens projekt med
`PROJEKT_TOKEN`. Skydden gäller från `main` (R34).
**Scale/Scope**: En ägare, några parallella sessioner på samma maskin.

## Constitution Check

- **II Testerna först**: skriptändringarna i T237 och T238 får röda tester först, med
  scenariernas id från spec 002 i namnen (`test_002_us3_s1_...`).
- **III Kvalitetsgrindar**: `make check` och CodeScene-grinden gäller skripten som all annan kod.
  Från T285 typkontrollerar mypy också `scripts/`, så att regel 8 i `CLAUDE.md` gäller dem.
- **Arbetsflöde**: granskning med frisk kontext (R32) och förgranskning (R35) gäller PR:er i
  spec 002 som i spec 001.
- **VIII Domändriven design**: arkitekturgrinden (R42) mäter kontextgränserna och kompletterar
  import-linter.
- Nya beroenden (R42, *Beroenden*): `grimp` blir ett direkt utvecklingsberoende (finns redan i
  `uv.lock` genom import-linter) och `jscpd` ett utvecklingsberoende från npm. Inget av dem
  körs i produktionen.
- Nytt beroende (R43 punkt 3): `v8-to-istanbul` blir ett utvecklingsberoende från npm. Det
  räknar om V8:s täckning från Chromium till rader i `frontend/src/*.ts` med hjälp av source
  maps. Utan det går täckningen bara att visa för den kompilerade JavaScript-koden, som
  ingen granskar. Det körs bara lokalt och i CI, av `scripts/v8_till_istanbul.mjs` med
  `node`, som importerar paketet från `node_modules`, aldrig i produktionen.
  Täckningen i Python kräver inget nytt beroende (R43 punkt 1).
- Nytt beroende (R46 punkt 2): `aws-cdk` blir ett utvecklingsberoende från npm med exakt
  version. Klienten användes redan med `npx --yes aws-cdk@2`, som hämtade den senaste
  versionen vid varje driftsättning. Den körs bara lokalt och i CI, aldrig i produktionen.
- Nytt beroende (R47 punkt 1): `pytest-xdist` blir ett utvecklingsberoende. Det kör
  enhets- och arkitekturtesterna på alla kärnor, så att `make check` går ungefär 80 sekunder
  fortare. Utan det väntar varje session, och varje autonom session som vill sluta, på
  testerna i följd. Det körs bara lokalt och i CI, aldrig i produktionen.
- **II Testerna först**: från revision 3 märks varje scenariotest med
  `@pytest.mark.scenario("<spec>", "<id>")` och behåller id:t i namnet (R43 punkt 5).

## Project Structure

### Documentation (this feature)

```text
specs/002-arbetssatt/
├── spec.md
├── plan.md
├── research.md        # index, ett beslut per fil
├── research/          # R30, R32–R37, R42, R43
└── tasks.md
```

### Source Code (repository root)

```text
scripts/               # uppgifter.py, konflikter.py, agentskydd.py, omradesskydd.py, …
agent/                 # start av autonoma sessioner (R34)
.github/workflows/     # agentgranskning, granskning, bocka-av, konflikter, agarens-godkannande
.claude/               # agents/, skills/, inställningar för hooks
docs/autonomt.md       # autonoma sessioner
tests/unit/            # tester för skripten och hookarna
```

**Structure Decision**: Koden för arbetssättet ligger i `scripts/`, `agent/`, `.github/` och
`.claude/`, utanför `src/djpiggvar/`. Den hör inte till någon avgränsad kontext i
webbplatsen, och `make arkitektur` gäller den inte.

## Leveransskivor

1. **Fas 1** (klar): granskning och parallella sessioner.
2. **Fas 2** (pågår): autonoma sessioner och subagenter.
3. **Fas 3** (issue #103): uppdelningen av specen och besluten, vertikala PR:er, efterarbete
   utan meddelande och unika id i hela repot. En PR.
4. **Fas 4** (issue #142): arkitekturgrinden (R42). Första PR:en är
   strukturen, grinden och dubbletterna (T272, T273, T276), före annan funktionalitet
   (ägarens beslut 2026-12-19). Sedan historiken, spårningen och agenternas instruktioner.
5. **Fas 5** (issue #144): verktyg, skydd och drift. Första PR:en är user story 5,
   testtäckningen och matrisen (T288, T289), i en PR (ägarens beslut 2026-12-20). Andra
   PR:en tar resten av fasen utom T278 (ägarens beslut 2026-12-20): genomgången av #85 med
   uppgifterna den gav (T284, T295–T298), mypy för `scripts/` (T285), versionerna av
   verktygen (T286, T287, R44), grinden för luckorna (T290), spårningen efter märkningen
   (T291) och resterna från #146 (T293, T294). T299 är manuell.
