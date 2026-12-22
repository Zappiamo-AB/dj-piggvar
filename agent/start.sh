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
# Kontrollerna före start, inställningarna, sessionens kataloger, git-konfigurationen och
# profilen sköts av scripts/agentstart.py i klonen (T210). Kvar här är det som formar miljön i
# processen som startar nono. Sessionen körs med nono. Efter 35 minuter stoppas sessionen, också
# det som körs i sandlådan.
#
# 1Password (research R34, T211): starten läser token för ett tjänstekonto som bara når
# agentens valv, genom 1Password-appen (Touch ID), och avslutar sedan appens inloggning. Nono
# och proxyn läser därefter med tjänstekontot. Med --tjanstekonto-ur-miljon tas token i
# stället från variabeln DJPIGGVAR_TJANSTEKONTO_TOKEN, utan Touch ID, för loopar som ägaren
# litar på. Också då avslutas appens inloggning. Utan flaggan används den variabeln inte.
set -euo pipefail

KLON="${HOME}/.local/share/dj-piggvar-agent/regler"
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
  plats="${TJANSTEKONTOTS_PLATS}"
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

[ $# -ge 1 ] ||
  avbryt "Ange sessionens worktree: start.sh [--tjanstekonto-ur-miljon] <worktree> [argument]"
# Skriptet skriver felet självt. Raderna på stdout står i dess docstring.
FORBEREDD="$(/usr/bin/python3 -E -s "${KLON}/scripts/agentstart.py" "$1")" || exit 1
shift
{
  IFS= read -r NAMN
  IFS= read -r SESSION
  IFS= read -r WORKTREE
  IFS= read -r DJPIGGVAR_AGENT_NYCKEL
  IFS= read -r TJANSTEKONTOTS_PLATS || true
} <<<"${FORBEREDD}"
export DJPIGGVAR_AGENT_NYCKEL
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
