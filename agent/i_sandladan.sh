#!/bin/sh
# Körs inne i sandlådan av agent/start.sh, som första kommando i en autonom session
# (research R34). Förbereder sessionens egen katalog för Claude Code och startar Claude Code.
#
# Katalogen är ny för varje session. Utan förberedelsen frågar Claude Code tre saker innan
# sessionen kommer igång, och den första kräver en värd som inte står på nätverkslistan:
#   1. Välkomstdialogen, som kontrollerar anslutningen mot platform.claude.com.
#   2. Frågan om att lita på mappen. Ägaren har valt worktreen genom att starta sessionen.
#      Huvudklonen betros också, eftersom Claude Code räknar subagenternas definitioner som
#      komna därifrån och annars inte kör rollernas egna hooks (research R35, T279). Filen
#      skrivs av agentskydd.py betrodda, som tar fram huvudklonen med git. Går det inte,
#      startar ingen session.
#   3. Frågan om projektets MCP-servrar. CodeScene-MCP:n fungerar inte i sandlådan (T208),
#      så sessionen körs utan MCP-servrar.
#
# Hookarna som är sessionens policy kopplas in här, från klonen av main som det här skriptet
# körs från, inte från worktreen. PreToolUse-hooken (scripts/agentskydd.py, T197) prövar varje
# verktygsanrop, och Stop-hooken (scripts/agentstopp.py, T198) kör make check när sessionen
# vill sluta. Besluten skrivs
# i revisionsspåret, en fil i sessionens egen katalog, bredvid CLAUDE_CONFIG_DIR och utanför
# worktreen. Sökvägen står i hookkommandona, inte i miljön. Inställningarna ges med --settings,
# som går före alla inställningsfiler. --setting-sources project gör att sessionens egna
# användarinställningar (settings.json i CLAUDE_CONFIG_DIR, som sessionen kan skriva) inte
# läses alls. CLAUDE.md och subagenterna i .claude/ läses fortfarande. Går inställningarna
# inte att skapa, startar ingen session.
#
# Argumenten skickas vidare till claude och står före flaggorna, eftersom --mcp-config annars
# läser uppgiftens text som ett av sina värden.
set -eu

REGLER="$(cd "$(dirname "$0")/.." && pwd -P)"
REVISIONSSPAR="$(dirname "${CLAUDE_CONFIG_DIR}")/revisionsspar.jsonl"
INSTALLNINGAR="$(/usr/bin/python3 -E -s "${REGLER}/scripts/agentskydd.py" installningar "${PWD}" "${REVISIONSSPAR}")"
[ -n "${INSTALLNINGAR}" ] || exit 1

BETRODDA="$(/usr/bin/python3 -E -s "${REGLER}/scripts/agentskydd.py" betrodda "${PWD}")"
[ -n "${BETRODDA}" ] || exit 1

mkdir -p "${CLAUDE_CONFIG_DIR}"
printf '%s\n' "${BETRODDA}" >"${CLAUDE_CONFIG_DIR}/.claude.json"

exec claude --permission-mode auto "$@" --setting-sources project --settings "${INSTALLNINGAR}" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}'
