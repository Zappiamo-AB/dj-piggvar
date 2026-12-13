#!/bin/sh
# Körs inne i sandlådan av agent/start.sh, som första kommando i en autonom session
# (research R34). Förbereder sessionens egen katalog för Claude Code och startar Claude Code.
#
# Katalogen är ny för varje session. Utan förberedelsen frågar Claude Code tre saker innan
# sessionen kommer igång, och den första kräver en värd som inte står på nätverkslistan:
#   1. Välkomstdialogen, som kontrollerar anslutningen mot platform.claude.com.
#   2. Frågan om att lita på mappen. Ägaren har valt worktreen genom att starta sessionen.
#   3. Frågan om projektets MCP-servrar. CodeScene-MCP:n fungerar inte i sandlådan (T208),
#      så sessionen körs utan MCP-servrar.
#
# Hooken som är sessionens policy (scripts/agentskydd.py, T197) kopplas in här, från klonen av
# main som det här skriptet körs från, inte från worktreen. Inställningarna ges med --settings,
# som går före alla inställningsfiler. --setting-sources project gör att sessionens egna
# användarinställningar (settings.json i CLAUDE_CONFIG_DIR, som sessionen kan skriva) inte
# läses alls. CLAUDE.md och subagenterna i .claude/ läses fortfarande. Går inställningarna
# inte att skapa, startar ingen session.
#
# Argumenten skickas vidare till claude och står före flaggorna, eftersom --mcp-config annars
# läser uppgiftens text som ett av sina värden.
set -eu

REGLER="$(cd "$(dirname "$0")/.." && pwd -P)"
INSTALLNINGAR="$(/usr/bin/python3 -I "${REGLER}/scripts/agentskydd.py" installningar "${PWD}")"
[ -n "${INSTALLNINGAR}" ] || exit 1

mkdir -p "${CLAUDE_CONFIG_DIR}"
printf '{"hasCompletedOnboarding":true,"projects":{"%s":{"hasTrustDialogAccepted":true}}}' "${PWD}" \
  >"${CLAUDE_CONFIG_DIR}/.claude.json"

exec claude --permission-mode auto "$@" --setting-sources project --settings "${INSTALLNINGAR}" \
  --strict-mcp-config --mcp-config '{"mcpServers":{}}'
