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
# Argumenten skickas vidare till claude och står före flaggorna för MCP, eftersom
# --mcp-config annars läser uppgiftens text som ett av sina värden.
set -eu

mkdir -p "${CLAUDE_CONFIG_DIR}"
printf '{"hasCompletedOnboarding":true,"projects":{"%s":{"hasTrustDialogAccepted":true}}}' "${PWD}" \
  >"${CLAUDE_CONFIG_DIR}/.claude.json"

exec claude --permission-mode auto "$@" --strict-mcp-config --mcp-config '{"mcpServers":{}}'
