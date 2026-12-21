# R44. Versionerna av verktygen (beslut 2026-12-20)

Del av [research för 002-arbetssatt](../research.md).

**Bakgrund**: Issue #128 och #129, T286 och T287. Ingen version av verktygen på datorn är
angiven eller kontrollerad. Två fall har redan gett problem:

- **uv.** Ägarens `uv` i PATH var 0.9.5 från Anaconda (`/opt/homebrew/anaconda3/bin/uv`),
  medan Homebrew hade 0.14.0 och CI tar den senaste med `astral-sh/setup-uv@v5`. En äldre uv
  kan skriva om `uv.lock` med en annan revision (förgranskningen av #127). `required-version`
  under `[tool.uv]` avböjdes då, eftersom ägarens uv skulle ha slutat fungera.
- **nono.** nono är sandlådan för de autonoma sessionerna och tolkar profilen från
  `scripts/agentprofil.py`, som är skyddet kring sessionen. R34 säger att 0.83.0 var
  installerad, och nu finns 0.84.0 via Homebrew, som uppdaterar automatiskt. En ny version
  kan ändra hur profilen tolkas utan att något märks.

Python är redan låst till 3.13 med `.python-version` (R43 punkt 15).

**Beslut** (ägarens svar 2026-12-20):

1. **uv uppgraderas och får en lägsta version.** Ägarens val: "Uppgradera, lägsta version".
   Ägaren tar bort Anacondas uv eller ändrar ordningen i PATH, så att Homebrews uv gäller.
   `required-version = ">=<versionen>"` sätts under `[tool.uv]` i `pyproject.toml`, med den
   version som gäller på datorn efter uppgraderingen. CI låser `astral-sh/setup-uv` till samma
   version med `version:`, så att låsfilen skrivs av samma uv lokalt och i CI. En för gammal
   uv stannar med ett fel i stället för att skriva om `uv.lock`.
2. **Verktygen på datorn får en lägsta version i planen.** Ägarens val: "Lägsta version,
   start.sh stannar". Planen (*Technical Context*) anger en lägsta version för nono, Node.js,
   uv, 1Password CLI, Claude Code och CodeScene-MCP:n (`cs-mcp`), och R34 anger vilken
   version av nono skydden senast prövades med. Versionerna 2026-12-20: nono 0.84.0, Node.js
   22.13.1 (CI kör `node-version: 22`), 1Password CLI 2.44.0, Claude Code 2.1.352, `cs-mcp`
   1.5.28 och datorns `/usr/bin/python3` 3.9.6.
3. **`agent/start.sh` kontrollerar nono.** Starten stannar med ett fel innan sessionen startar
   när `nono --version` är äldre än den lägsta versionen, och skriver en varning när den är
   nyare än den prövade, så att ägaren vet att skydden bör prövas igen (`docs/autonomt.md`, *Starta en session*, stycket *Versionen av nono*). Versionerna står som konstanter i klonen, som
   resten av starten, så att en session inte kan ändra dem. De andra verktygen kontrolleras
   inte vid starten. Sedan T210 (2026-12-21) gör `scripts/agentstart.py` kontrollen, och
   `agent/start.sh` anropar skriptet.

**Motivering**: En lägsta version stoppar det som bevisligen inte fungerar utan att stoppa
varje uppdatering. Homebrew uppdaterar nono av sig själv, så en exakt version skulle få
starten att stanna ofta. Varningen för en nyare nono räcker, eftersom ägaren startar varje
session och kan välja att pröva skydden först. nono kontrolleras men inte de andra verktygen,
eftersom bara nono bär ett skydd.

**Alternativ som övervägdes**:

- *Ingen spärr för uv, lås om från `main`.* Avböjt: felet syns först i en diff av `uv.lock`.
- *Exakt version för nono.* Avböjt: varje uppdatering i Homebrew skulle kräva ett prov och en
  PR innan nästa start.
- *Bara dokumentera versionerna.* Avböjt: en ny nono kan ändra skydden utan att något märks.
- *Låsa nono med `brew pin`.* Inte valt: det gäller bara ägarens dator och syns inte i repot.
