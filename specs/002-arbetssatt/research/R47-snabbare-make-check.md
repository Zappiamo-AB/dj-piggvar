# R47. Snabbare `make check` (beslut 2026-12-21)

**Bakgrund**: `make check` tar flera minuter. Det är långt för den som väntar på att en liten
ändring ska bli grön, och en autonom session kör den varje gång den vill sluta (R34). T318
ber om en analys av två vägar: (a) ett snabbare mål för ändringar som bara rör konfiguration
eller dokumentation och (b) parallella tester med `pytest-xdist`. Inget byggs förrän ägaren
har beslutat.

**Mätningen 2026-12-21** (T318): en ren worktree från `main` (`af21626`) på ägarens dator
(28 kärnor), efter `uv sync` och `npm ci`, med varmt cache för mypy. En testskrivare och en
implementerare arbetade samtidigt i en annan worktree, så tiderna kan vara något högre än i
ett lugnt läge. Varje del kördes för sig med samma flaggor som i `Makefile`.

| Del | Tid (s) |
|---|---|
| `lint` (ruff och Biome) | 1,5 |
| `typecheck` (mypy och tsc) | 26,6 |
| `arkitektur` och `arkitekturgrind` | 2,3 |
| `kravmatrisgrind` | 14,2 |
| `validera` och `build` | 1,1 |
| `pytest tests/unit` (2 180 tester) | 83,6 |
| `pytest tests/arkitektur` (149) | 48,8 |
| `pytest tests/integration` (236) | 21,0 |
| `pytest tests/infra`, `innehall` och `sajt` | 7,8 |
| Hela `make check` i ett svep | 175,8 |

- Testerna är ungefär 160 av 176 sekunder, om delarna räknas var för sig. Enhetstesterna och
  arkitekturtesterna står för 130.
- Täckningen kostar ungefär en fjärdedel: enhetstesterna tar 65,5 s och integrationstesterna
  16,4 s utan `--cov`.
- De långsammaste enskilda testerna kör hela verktyg på repot, till exempel kravmatrisen
  (6,8 s), `make spar` (4,9 s) och git-historiken i arkitekturtesterna (ungefär 1 s styck).

**Prov med `pytest-xdist`**, tillfälligt med `uv run --with pytest-xdist … -n auto`, utan att
ändra beroendena:

| Nivå | I följd (s) | Parallellt (s) |
|---|---|---|
| `tests/unit` | 83,6 | 32,0 |
| `tests/arkitektur` | 48,8 | 20,4, ett test föll |
| `tests/integration` | 21,0 | 22,0 |

- Täckningen med `--cov-context=test` fungerar med xdist.
- Ett arkitekturtest föll: `test_en_jscpd_konfig_i_repots_rot_doljer_inga_dubbletter`
  (`tests/arkitektur/test_dubbletter_utan_jscpd_konfig.py`) skriver `.jscpd.json` i repots rot,
  och två fall av testet krockar när de körs samtidigt. Testerna är alltså inte helt
  oberoende av varandra. Det testet och andra som skriver i repot behöver en egen katalog
  eller märkas så att de körs i följd.
- Integrationstesterna blir inte snabbare. Varför är inte undersökt.

**Förslag** (ägaren sa ja till punkt 1 och 2 den 2026-12-21: "Ja till R47, gör
pytest-xdist och make check-dok"):

1. **(b) först, för enhets- och arkitekturtesterna.** `pytest-xdist` blir ett
   utvecklingsberoende, med motivering i planen (konstitutionen, *beroenden i projektet*).
   `make test` kör `tests/unit` och `tests/arkitektur` med `-n auto`, och de andra nivåerna som
   i dag. Testerna som skriver i repots rot rättas först, och `make check` körs några gånger
   med xdist för att visa att inget annat test beror på ordningen. Beräknad vinst: ungefär
   80 sekunder, så att `make check` tar under två minuter. Att `pytest-timeout` med
   `timeout_method = "signal"` fungerar i xdists arbetare är inte prövat. Det prövas i samma
   uppgift, med testet `tests/unit/test_tidsgrans_for_testerna.py`.
2. **(a) bara för dokument.** Ett mål `make check-dok` med `lint` och `kravmatrisgrind`, för
   ändringar som bara rör `specs/`, `docs/` och `CLAUDE.md`. Det är samma gräns som för
   förgranskningen. Hela `make check` körs i CI före merge som i dag. Ett snabbare mål för
   konfiguration rekommenderas inte: att välja ut "de berörda testerna" kräver antingen ett
   verktyg till (till exempel `pytest-testmon`) eller en handskriven karta, som blir fel.
3. Typkontrollen (27 s) och kravmatrisgrinden (14 s) kan bli egna uppgifter senare, om de
   fortfarande känns långa efter punkt 1.

**Beslut** (ägarens svar 2026-12-21): punkt 1 och 2 byggs, punkt 3 väntar.

- Punkt 1 är T324: `pytest-xdist` för `tests/unit` och `tests/arkitektur`, efter att testerna
  som skriver i repots rot har rättats.
- Punkt 2 är T325: `make check-dok` för ändringar som bara rör `specs/`, `docs/` och
  `CLAUDE.md`.
  Målet kör också testet för unika uppgifts-id, eftersom en PR som bara rör dokument kan ta
  ett id som en annan session redan har tagit (förgranskningen av #161, förslag 1).
  *Ändrat 2027-01-02:* målet kör också arkitekturgrinden, och CI kör bara det här målet när en
  push bara ändrar dokument sedan PR:ens senaste gröna commit (T466,
  [R66](./R66-ci-kor-mindre.md) punkt 3). Hela `make check` har då redan körts för den commiten.
- CI kör fortfarande testnivåerna i följd (`.github/workflows/ci.yml`), eftersom CI kör
  `pytest` per nivå och inte `make test` (ägarens beslut 2026-12-21: "Vi lämnar CI som den
  är.").
  *Ändrat 2027-01-02:* ägaren har beslutat att xdist prövas i CI (T467,
  [R66](./R66-ci-kor-mindre.md) punkt 2.7).

**Resultatet** (T324, 2026-12-21, samma dator): `make check` kördes tre gånger med xdist,
med tom `.tackning` före varje körning. Alla tre gick igenom och inget test föll.

| Körning | Hela `make check` (s) | `tests/unit` (s) | `tests/arkitektur` (s) | `tests/integration` (s) |
|---|---|---|---|---|
| 1 | 87 | 27,9 | 14,7 | 23,4 |
| 2 | 85 | 28,8 | 14,5 | 21,6 |
| 3 | 83 | 28,3 | 14,4 | 21,1 |

- I följd, på commiten med testerna före koden, tog `tests/unit` 101,8 s och `tests/arkitektur`
  47,0 s, och `make test` ensam 2 min 58 s. `make check` tar alltså under halva tiden mot
  förut, bättre än beräkningen i punkt 1.
- Täckningen (`make tackning`, `make tackningsgrind`) och `make kravmatris` gav samma utskrift
  med och utan xdist, utom tiden för insamlingen av testerna.
- Det enda test som skrev i repots rot, `test_en_jscpd_konfig_i_repots_rot_doljer_inga_dubbletter`,
  skriver nu i en kopia av `scripts/` i `tmp_path`.
- `pytest-timeout` med `timeout_method = "signal"` fäller ett test som hänger i en
  xdist-arbetare (`tests/unit/test_tidsgrans_for_testerna.py`).

**Prov i sandlådan 2026-12-21** (förgranskningen av #161, förslag 2, ägarens beslut samma dag:
"Testa make test i sandlådan."): `make test` från commit `2d68258` kördes i nono 0.84.0 med
profilen från `scripts/agentprofil.py`, som i en autonom session, i en egen worktree och med
`PATH` filtrerad som i `agent/start.sh`. Inloggningarna till GitHub och Anthropic togs bort ur
profilen, eftersom testerna inte behöver dem. Filsystemet och nätverket var som i en session.
xdist startade 28 arbetare för både `tests/unit` och `tests/arkitektur`, och alla nivåer gick
igenom (2 268, 236, 149, 87 och 33 tester) på 1 min 14 s. En första körning med sessionens
ofiltrerade `PATH` föll i `tests/unit/test_paketera_lambda.py`, eftersom ett `rm` under
`~/.claude/` nekades i sandlådan. Det beror på provet och inte på xdist: `agent/start.sh` tar
bort de katalogerna ur `PATH`.

**Alternativ som övervägdes**: att köra testerna utan täckning lokalt och med täckning i CI
(sparar ungefär en fjärdedel men gör `make tackningsgrind` meningslös lokalt), att köra
nivåerna parallellt med `make -j` (testerna delar samma täckningskatalog och skrivningar i
repot, så samma oberoende krävs som för xdist, men med mindre vinst) och `pytest-testmon` (ett
beroende till och ett cache som kan bli fel).

**Källa**: mätningen ovan, `Makefile` (`check`, `test`, `MED_TACKNING`) och `pyproject.toml`
(`timeout`, `timeout_method`), lästa 2026-12-21.
