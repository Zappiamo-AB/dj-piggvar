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
en baslinje som spärrhake (research R42).

Detaljer och alternativ står i [research.md](./research.md), ett beslut per fil.

## Technical Context

**Language/Version**: Python 3.13 för skripten i `scripts/`, bara standardbiblioteket där
arbetsflödena kör dem utan `uv sync` (R33). Bash i `agent/`.
**Primary Dependencies**: GitHub Actions, `gh`, Claude Code (agenter, hooks, skills),
CodeScene-MCP:n, nono (sandlådan, R34), 1Password CLI.
**Storage**: Filer i repot (`specs/*/tasks.md`), GitHubs issues, etiketter och projektboard.
**Testing**: pytest i `tests/unit/` för skripten och hookarna, och i `tests/arkitektur/` för
arkitekturgrinden.
**Target Platform**: Ägarens Mac (sessioner och sandlådan) och GitHub Actions (`ubuntu-latest`).
**Project Type**: Verktyg och arbetsflöden kring repot, ingen del av webbplatsen.
**Constraints**: Inga hemligheter i repot. CI når AWS via OIDC och organisationens projekt med
`PROJEKT_TOKEN`. Skydden gäller från `main` (R34).
**Scale/Scope**: En ägare, några parallella sessioner på samma maskin.

## Constitution Check

- **II Testerna först**: skriptändringarna i T237 och T238 får röda tester först, med
  scenariernas id från spec 002 i namnen (`test_002_us3_s1_...`).
- **III Kvalitetsgrindar**: `make check` och CodeScene-grinden gäller skripten som all annan kod.
- **Arbetsflöde**: granskning med frisk kontext (R32) och förgranskning (R35) gäller PR:er i
  spec 002 som i spec 001.
- **VIII Domändriven design**: arkitekturgrinden (R42) mäter kontextgränserna och kompletterar
  import-linter.
- Nya beroenden (R42, *Beroenden*): `grimp` blir ett direkt utvecklingsberoende (finns redan i
  `uv.lock` genom import-linter) och `jscpd` ett utvecklingsberoende från npm. Inget av dem
  körs i produktionen.

## Project Structure

### Documentation (this feature)

```text
specs/002-arbetssatt/
├── spec.md
├── plan.md
├── research.md        # index, ett beslut per fil
├── research/          # R30, R32–R37, R42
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
