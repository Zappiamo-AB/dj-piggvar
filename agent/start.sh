#!/bin/bash
# Startar en autonom agentsession i sandlådan (research R34, docs/autonomt.md).
#
#   ~/.local/share/dj-piggvar-agent/regler/agent/start.sh <worktree> [argument till claude]
#
# Kör alltid skriptet från klonen av main, aldrig från en worktree. En session har skrivrätt i
# sin worktree, så en kopia där kan vara ändrad. Skriptet hämtar därför main från GitHub till
# klonen och startar om sig självt därifrån. Går hämtningen inte, startas ingen session.
#
# Sessionen körs med nono. Profilen skapas av scripts/agentprofil.py i klonen. Efter 35 minuter
# stoppas sessionen, också det som körs i sandlådan.
set -euo pipefail

KATALOG="${HOME}/.local/share/dj-piggvar-agent"
KLON="${KATALOG}/regler"
HEM="${KATALOG}/hem"
INSTALLNINGAR="${HOME}/.config/dj-piggvar-agent/installningar"
SESSIONER="${HOME}/.local/state/dj-piggvar-agent/sessioner"
REPO="https://github.com/Zappiamo-AB/dj-piggvar.git"
TIDSGRANS_SEKUNDER=2100

avbryt() {
  echo "start: $*" >&2
  exit 1
}

uppdatera_klonen() {
  [ -d "${KLON}/.git" ] || avbryt "Klonen saknas. Skapa den med: git clone ${REPO} ${KLON}"
  git -C "${KLON}" fetch --quiet origin main ||
    avbryt "Kunde inte hämta main från GitHub. Ingen session startas."
  git -C "${KLON}" checkout --quiet --force --detach FETCH_HEAD ||
    avbryt "Kunde inte uppdatera klonen till main."
}

las_installning() {
  [ -f "${INSTALLNINGAR}" ] || avbryt "Inställningarna saknas: ${INSTALLNINGAR} (docs/autonomt.md)"
  sed -n "s/^$1=//p" "${INSTALLNINGAR}" | head -n 1
}

# Varje session får en egen, ny katalog för Claude Codes konfiguration och för cachar. Den
# gemensamma katalogen ovanför är inte skrivbar i någon sandlåda, så bara starten skriver där.
# En session når alltså inte en annan sessions inställningar, hooks, minne eller cachar, och
# kan inte lägga länkar där starten skriver. mkdir utan -p vägrar om namnet redan finns.
skapa_sessionens_hem() {
  [ ! -L "${HEM}" ] || avbryt "Agentens katalog är en länk: ${HEM}. Ta bort den och starta igen."
  mkdir -p "${HEM}" || avbryt "Kunde inte skapa ${HEM}"
  HEM="$(cd "${HEM}" && pwd -P)"
  SESSIONSHEM="${HEM}/${NAMN}"
  mkdir "${SESSIONSHEM}" || avbryt "Sessionens katalog finns redan: ${SESSIONSHEM}"
}

# Sessionens git-konfiguration skrivs i sessionens egen katalog, som sandlådan bara får läsa
# den här filen i. Ägarens ~/.gitconfig används inte.
skriv_gitconfig() {
  mkdir -p "${SESSION}/delat"
  cp "${KLON}/agent/gitconfig" "${GITCONFIG}"
  # Om adressen till origin har ett användarnamn tas det bort, så att proxyn loggar in som appen.
  local origin anvandare
  origin="$(git -C "${WORKTREE}" remote get-url origin)"
  anvandare="$(printf '%s' "${origin}" | sed -n 's|^https://\([^@/]*\)@github.com/.*|\1|p')"
  if [ -n "${anvandare}" ]; then
    printf '[url "https://github.com/"]\n\tinsteadOf = https://%s@github.com/\n' "${anvandare}" >>"${GITCONFIG}"
  fi
}

skapa_profil() {
  local claude_token codescene_token
  claude_token="$(las_installning DJPIGGVAR_CLAUDE_TOKEN)"
  codescene_token="$(las_installning DJPIGGVAR_CODESCENE_TOKEN)"
  /usr/bin/python3 "${KLON}/scripts/agentprofil.py" \
    --worktree "${WORKTREE}" --gitdir "${GITDIR}" --egen-gitdata "${EGEN_GITDATA}" \
    --gitconfig "${GITCONFIG}" --klon "${KLON}" --hem "${SESSIONSHEM}" \
    --claude-token "${claude_token}" --codescene-token "${codescene_token}" \
    >"${SESSION}/profil.json" || avbryt "Profilen kunde inte skapas."
}

# Vakten stoppar sessionen när tiden är slut. nono stop avslutar också det som körs i sandlådan.
starta_vakten() {
  local sessionens_pid=$$
  (
    sekunder=0
    while [ "${sekunder}" -lt "${TIDSGRANS_SEKUNDER}" ] && kill -0 "${sessionens_pid}" 2>/dev/null; do
      sleep 5
      sekunder=$((sekunder + 5))
    done
    if kill -0 "${sessionens_pid}" 2>/dev/null; then
      nono stop "${NAMN}"
    fi
  ) >/dev/null 2>&1 &
}

if [ "${DJPIGGVAR_AGENT_FRAN_KLONEN:-}" != "1" ]; then
  uppdatera_klonen
  DJPIGGVAR_AGENT_FRAN_KLONEN=1 exec "${KLON}/agent/start.sh" "$@"
fi

[ $# -ge 1 ] || avbryt "Ange sessionens worktree: start.sh <worktree> [argument till claude]"
WORKTREE="$(cd "$1" && pwd -P)" || avbryt "Worktreen finns inte: $1"
shift
GITDIR="$(cd "${WORKTREE}" && cd "$(git rev-parse --git-common-dir)" && pwd -P)" ||
  avbryt "Inte en git-worktree: ${WORKTREE}"
EGEN_GITDATA="$(cd "${WORKTREE}" && cd "$(git rev-parse --git-dir)" && pwd -P)"
# Gits data ska ligga utanför det som en session får skriva fritt i. Pekarfilerna är
# skrivskyddade i sandlådan, och det här är en andra kontroll före start.
case "${GITDIR}/" in
"${HEM}/"*) avbryt "Worktreen pekar på gits data i agentens katalog: ${GITDIR}" ;;
esac
# I huvudutcheckningen ligger index och HEAD i roten av .git, som är skrivskyddad i sandlådan.
[ "${GITDIR}" != "${WORKTREE}/.git" ] ||
  avbryt "En autonom session körs i en egen worktree, inte i huvudutcheckningen."
# Ett repo utan .git (bara HEAD, objects och refs i en katalog) går inte att förbjuda i
# sandlådan. Den här inställningen gör att git inte läser ett sådant.
[ "$(git config --global --get safe.bareRepository)" = "explicit" ] ||
  avbryt "Kör först: git config --global safe.bareRepository explicit (docs/autonomt.md)"
# En tidigare session ska inte ha lämnat ett eget repo eller en undermodul i worktreen.
# git status läser en sådan konfiguration, också utanför sandlådan.
if [ -n "$(find "${WORKTREE}" -mindepth 2 -name .git -not -path "${WORKTREE}/.git/*" -print -quit)" ] ||
  git -C "${WORKTREE}" ls-files --stage | grep -q '^160000 '; then
  avbryt "Worktreen innehåller ett eget repo eller en undermodul. Ta bort det före start."
fi
NAMN="djp-$(date +%H%M%S)-$$"
SESSION="${SESSIONER}/$(date +%Y%m%d)-${NAMN}"
GITCONFIG="${SESSION}/delat/gitconfig"

DJPIGGVAR_AGENT_NYCKEL="$(las_installning DJPIGGVAR_AGENT_NYCKEL)"
export DJPIGGVAR_AGENT_NYCKEL
skapa_sessionens_hem
skriv_gitconfig
skapa_profil
starta_vakten

cd "${WORKTREE}"
echo "start: session ${NAMN}, högst $((TIDSGRANS_SEKUNDER / 60)) minuter. Logg: ${SESSION}/nono.log" >&2
# Inloggningar till 1Password i miljön tas bort, så att ägaren godkänner i 1Password-appen.
exec env -u OP_SERVICE_ACCOUNT_TOKEN -u OP_CONNECT_HOST -u OP_CONNECT_TOKEN \
  nono run -s -v --name "${NAMN}" --profile "${SESSION}/profil.json" --allow-cwd \
  --log-file "${SESSION}/nono.log" -- \
  /bin/sh -c 'mkdir -p "${CLAUDE_CONFIG_DIR}" && exec claude --permission-mode auto "$@"' claude "$@"
