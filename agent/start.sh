#!/bin/bash
# Startar en autonom agentsession i sandlådan (research R34, docs/autonomt.md).
#
#   ~/.local/share/dj-piggvar-agent/regler/agent/start.sh [--tjanstekonto-ur-miljon] \
#       <worktree> [argument till claude]
#
# Kör alltid skriptet från klonen av main, aldrig från en worktree. En session har skrivrätt i
# sin worktree, så en kopia där kan vara ändrad. Skriptet hämtar därför main från GitHub till
# klonen och startar om sig självt därifrån. Går hämtningen inte, startas ingen session.
#
# Sessionen körs med nono. Profilen skapas av scripts/agentprofil.py i klonen. Efter 35 minuter
# stoppas sessionen, också det som körs i sandlådan.
#
# 1Password (research R34, T211): starten läser token för ett tjänstekonto som bara når
# agentens valv, genom 1Password-appen (Touch ID), och avslutar sedan appens inloggning. Nono
# och proxyn läser därefter med tjänstekontot. Med --tjanstekonto-ur-miljon tas token i
# stället från variabeln DJPIGGVAR_TJANSTEKONTO_TOKEN, utan Touch ID, för loopar som ägaren
# litar på. Också då avslutas appens inloggning. Utan flaggan används den variabeln inte.
set -euo pipefail

KATALOG="${HOME}/.local/share/dj-piggvar-agent"
KLON="${KATALOG}/regler"
HEM="${KATALOG}/hem"
INSTALLNINGAR="${HOME}/.config/dj-piggvar-agent/installningar"
SESSIONER="${HOME}/.local/state/dj-piggvar-agent/sessioner"
REPO="https://github.com/Zappiamo-AB/dj-piggvar.git"
TIDSGRANS_SEKUNDER=2100
# Versionerna av nono (research R44 punkt 2 och 3): en äldre än den lägsta stoppar starten, och
# en nyare än den som skydden är prövade med ger en varning (docs/autonomt.md).
LAGSTA_NONO="0.84.0"
PROVADE_NONO="0.84.0"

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

# Versionen som ett tal som går att jämföra: 0.84.0 blir 000000084000000.
versionen_som_tal() {
  local storre mindre rattelse
  IFS=. read -r storre mindre rattelse <<<"$1"
  printf '%03d%06d%06d' "${storre:-0}" "${mindre:-0}" "${rattelse:-0}"
}

kontrollera_nono() {
  local utskrift version
  utskrift="$(nono --version 2>/dev/null)" || avbryt "nono saknas eller svarar inte på --version."
  version="$(printf '%s\n' "${utskrift}" | sed -n 's/^nono \([0-9]*\.[0-9]*\.[0-9]*\).*/\1/p' | head -n 1)"
  [ -n "${version}" ] || avbryt "Versionen av nono går inte att läsa: ${utskrift}"
  if [ "$(versionen_som_tal "${version}")" -lt "$(versionen_som_tal "${LAGSTA_NONO}")" ]; then
    avbryt "nono ${version} är äldre än ${LAGSTA_NONO}, den lägsta versionen. Uppgradera med brew upgrade nono."
  fi
  if [ "$(versionen_som_tal "${version}")" -gt "$(versionen_som_tal "${PROVADE_NONO}")" ]; then
    echo "start: varning: nono ${version} är nyare än ${PROVADE_NONO}, som skydden är prövade med (docs/autonomt.md)." >&2
  fi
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

# Appens inloggning når hela ägarens 1Password och ska inte ligga kvar under sessionen.
# Med --all loggas alla konton ut, också när flera är inloggade (T296). Kommandot är ofarligt
# när ingen inloggning finns. Misslyckas det avbryts inte starten, men ägaren får veta att
# inloggningen kan ligga kvar.
avsluta_appens_inloggning() {
  op signout --all >/dev/null 2>&1 ||
    echo "start: op signout --all misslyckades, 1Password-appens inloggning kan ligga kvar." >&2
}

# Tjänstekontots token, på ett av tre sätt:
# 1. Med flaggan: ur ägarens miljö, utan läsning genom 1Password-appen.
# 2. Utan flaggan, med raden DJPIGGVAR_TJANSTEKONTO i inställningsfilen: läst genom appen från
#    platsen på raden. Är värdet på platsen tomt avbryts starten.
# 3. Utan flaggan och utan raden: inget tjänstekonto. Nono och proxyn läser genom appen som
#    före T211, och appens inloggning får därför ligga kvar.
# I fall 1 och 2 avslutas sedan appens inloggning.
las_tjanstekontots_token() {
  local plats
  if [ "${UR_MILJON}" = "1" ]; then
    TJANSTEKONTOTS_TOKEN="${TOKEN_UR_MILJON}"
    avsluta_appens_inloggning
    return
  fi
  plats="$(las_installning DJPIGGVAR_TJANSTEKONTO)"
  if [ -z "${plats}" ]; then
    echo "start: inget tjänstekonto i inställningarna, 1Password läses genom appen." >&2
    return
  fi
  TJANSTEKONTOTS_TOKEN="$(op read "${plats}")" ||
    avbryt "Kunde inte läsa tjänstekontots token. Är 1Password upplåst och platsen rätt?"
  [ -n "${TJANSTEKONTOTS_TOKEN}" ] ||
    avbryt "Tjänstekontots token är tom på platsen i DJPIGGVAR_TJANSTEKONTO. Ingen session."
  avsluta_appens_inloggning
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

# Inloggningar till 1Password i ägarens miljö används aldrig: de kan vara gamla eller nå mer
# än agentens valv. De tas bort här, före första läsningen med op. Projektets egen variabel
# sparas i skriptet och tas bort ur miljön, så att inget som starten kör härifrån ärver den.
# Före omstarten ovan finns variablerna kvar: git fetch och git checkout i uppdatera_klonen
# ärver dem, och det gör också omstarten själv, fram till den här raden.
TOKEN_UR_MILJON="${DJPIGGVAR_TJANSTEKONTO_TOKEN:-}"
unset DJPIGGVAR_TJANSTEKONTO_TOKEN OP_SERVICE_ACCOUNT_TOKEN OP_CONNECT_HOST OP_CONNECT_TOKEN
for namn in $(compgen -v OP_SESSION_ || true); do
  unset "${namn}"
done
TJANSTEKONTOTS_TOKEN=""
UR_MILJON=0
if [ "${1:-}" = "--tjanstekonto-ur-miljon" ]; then
  UR_MILJON=1
  shift
  [ -n "${TOKEN_UR_MILJON}" ] ||
    avbryt "--tjanstekonto-ur-miljon kräver DJPIGGVAR_TJANSTEKONTO_TOKEN (docs/autonomt.md)."
fi

kontrollera_nono

[ $# -ge 1 ] ||
  avbryt "Ange sessionens worktree: start.sh [--tjanstekonto-ur-miljon] <worktree> [argument]"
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
las_tjanstekontots_token
starta_vakten

cd "${WORKTREE}"
echo "start: session ${NAMN}, högst $((TIDSGRANS_SEKUNDER / 60)) minuter. Logg: ${SESSION}/nono.log" >&2
# Token sätts först här, bara för nono och proxyn. Profilen släpper inte in den i sandlådan.
# Den exporteras i stället för att stå i ett kommando, där den hade synts i processlistan.
if [ -n "${TJANSTEKONTOTS_TOKEN}" ]; then
  export OP_SERVICE_ACCOUNT_TOKEN="${TJANSTEKONTOTS_TOKEN}"
fi
# Katalogerna under ~/.claude/ tas bort ur PATH (T307, research R34). Ägarens rm-skydd står
# där först, och sandlådan nekar att köra det, så att varje rm i sessionen misslyckas.
PATH="$(printf '%s' "${PATH}" | awk -v RS=':' -v ORS=':' -v claude="${HOME}/.claude/" \
  'index($0, claude) != 1' | sed 's/:$//')"
export PATH
exec nono run -s -v --name "${NAMN}" --profile "${SESSION}/profil.json" --allow-cwd \
  --log-file "${SESSION}/nono.log" -- /bin/sh "${KLON}/agent/i_sandladan.sh" "$@"
