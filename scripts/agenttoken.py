"""Hämtar en kortlivad token för GitHub-appen `dj-piggvar-agent` (research R34 punkt 2).

En autonom session får aldrig se appens privata nyckel eller dess token. Skriptet körs därför
**utanför sandlådan**, av nonos proxy, som lägger på token på sessionens anrop till GitHub:

1. Den privata nyckeln läses från 1Password med `op read`. Den skrivs aldrig till disk.
   `op` läser med tjänstekontot som bara når agentens valv, när `agent/start.sh` har satt
   `OP_SERVICE_ACCOUNT_TOKEN` för proxyn (research R34, T211). Annars läser `op` genom
   1Password-appen, och ägaren godkänner där. Connect och sparade sessioner i miljön
   används aldrig.
2. Skriptet signerar en JWT med `openssl`. Den gäller i högst tio minuter.
3. GitHub byter JWT:n mot en token som gäller i en timme, bara för det här repot och utan rätt
   till arbetsflöden.

Token skrivs på stdout och ingenting annat. Nyckelns plats i 1Password står inte i repot, utan
i miljövariabeln `DJPIGGVAR_AGENT_NYCKEL` (`op://valv/objekt/fält`):

    DJPIGGVAR_AGENT_NYCKEL=op://... python3 scripts/agenttoken.py          # för GitHubs API
    DJPIGGVAR_AGENT_NYCKEL=op://... python3 scripts/agenttoken.py --git    # för git push

Med `--git` skrivs `x-access-token:<token>`, den form som proxyn gör basic auth av.

Körs skriptet för hand i en terminal där `OP_SERVICE_ACCOUNT_TOKEN` redan finns, läser `op` med
den i stället för genom 1Password-appen. Är den token gammal misslyckas läsningen, och felet
nämner då variabelns namn. Ta bort den för körningen med `env -u`:

    env -u OP_SERVICE_ACCOUNT_TOKEN DJPIGGVAR_AGENT_NYCKEL=op://... python3 scripts/agenttoken.py

Skriptet använder bara standardbiblioteket, så att det går att köra utan `uv sync`.
"""

# Nonos proxy kör skriptet med datorns egen `python3`. På macOS är det Python 3.9, som inte
# förstår `bytes | None` utan den här raden.
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Mapping

# Appens id och installationens id är inte hemliga (docs/drift.md §3).
APP_ID = "6193059"
INSTALLATION_ID = "192315065"
REPO = "dj-piggvar"
# Token får mindre än appen har: organisationens projekt behövs inte för att pusha och öppna PR.
RATTIGHETER = {"contents": "write", "pull_requests": "write", "issues": "write"}
NYCKEL_VARIABEL = "DJPIGGVAR_AGENT_NYCKEL"
# Inloggningar till 1Password som starten aldrig sätter, och som därför tas bort innan `op`
# körs. `OP_SERVICE_ACCOUNT_TOKEN` släpps igenom: `agent/start.sh` tar bort den ur ägarens
# miljö och sätter den själv, med token för tjänstekontot som bara når agentens valv.
OP_INLOGGNINGAR = ("OP_CONNECT_HOST", "OP_CONNECT_TOKEN")
TJANSTEKONTO_VARIABEL = "OP_SERVICE_ACCOUNT_TOKEN"
OP_SESSION_PREFIX = "OP_SESSION_"
BAKAT_SEKUNDER = 60  # klockorna hos GitHub och på datorn går inte exakt lika
GILTIG_SEKUNDER = 540  # GitHub tillåter högst tio minuter från iat till exp
TIDSGRANS_SEKUNDER = 30


class Tokenfel(Exception):
    """Ett fel som ska visas för ägaren. Texten innehåller aldrig nyckeln eller token."""


def base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _json_del(innehall: Mapping[str, object]) -> str:
    return base64url(json.dumps(innehall, separators=(",", ":")).encode())


def osignerad_jwt(nu: int) -> str:
    """Huvud och innehåll, de två delar som signeras."""
    huvud = {"alg": "RS256", "typ": "JWT"}
    innehall = {"iat": nu - BAKAT_SEKUNDER, "exp": nu + GILTIG_SEKUNDER, "iss": APP_ID}
    return f"{_json_del(huvud)}.{_json_del(innehall)}"


def kor(
    kommando: tuple[str, ...],
    indata: bytes | None = None,
    oppna_fd: tuple[int, ...] = (),
    miljo: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Kör ett program. Ett program som saknas ger ett fel som ägaren kan läsa."""
    try:
        return subprocess.run(
            kommando, input=indata, capture_output=True, pass_fds=oppna_fd, env=miljo, check=False
        )
    except FileNotFoundError:
        raise Tokenfel(f"{kommando[0]} är inte installerat eller finns inte i PATH.") from None


def signera(osignerad: str, nyckel: str) -> str:
    """Signerar med `openssl`. Nyckeln går genom ett rör och hamnar aldrig i en fil."""
    las_anda, skriv_anda = os.pipe()
    os.write(skriv_anda, nyckel.encode())
    os.close(skriv_anda)
    try:
        svar = kor(
            ("openssl", "dgst", "-sha256", "-sign", f"/dev/fd/{las_anda}"),
            indata=osignerad.encode(),
            oppna_fd=(las_anda,),
        )
    finally:
        os.close(las_anda)
    if svar.returncode != 0:
        raise Tokenfel("openssl kunde inte signera. Är det appens privata nyckel i 1Password?")
    return f"{osignerad}.{base64url(svar.stdout)}"


def tokenforfragan(jwt: str) -> urllib.request.Request:
    adress = f"https://api.github.com/app/installations/{INSTALLATION_ID}/access_tokens"
    kropp = {"repositories": [REPO], "permissions": RATTIGHETER}
    return urllib.request.Request(
        adress,
        data=json.dumps(kropp).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {jwt}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )


def las_token(svar: str) -> str:
    try:
        token = json.loads(svar).get("token")
    except (json.JSONDecodeError, AttributeError):
        token = None
    if not token:
        raise Tokenfel("GitHub svarade utan token.")
    return str(token)


def nyckelns_plats(miljo: Mapping[str, str]) -> str:
    plats = miljo.get(NYCKEL_VARIABEL, "")
    if not plats.startswith("op://"):
        raise Tokenfel(f"Sätt {NYCKEL_VARIABEL} till nyckelns plats i 1Password (op://...).")
    return plats


def _ar_op_inloggning(namn: str) -> bool:
    return namn in OP_INLOGGNINGAR or namn.startswith(OP_SESSION_PREFIX)


def op_miljo(miljo: Mapping[str, str]) -> dict[str, str]:
    """Miljön för `op` utan Connect och sparade sessioner. Kvar blir tjänstekontots token
    från starten, eller ingen inloggning, och då godkänner ägaren i 1Password-appen."""
    return {namn: varde for namn, varde in miljo.items() if not _ar_op_inloggning(namn)}


def _lasfelets_text(miljo: Mapping[str, str]) -> str:
    """Felets text när `op` inte kunde läsa. Variabelns namn nämns, aldrig värdet eller platsen."""
    if TJANSTEKONTO_VARIABEL in miljo:
        return (
            f"op kunde inte läsa nyckeln med tjänstekontot i {TJANSTEKONTO_VARIABEL}. "
            "Är token gammal? Ta bort variabeln ur miljön för att läsa genom 1Password-appen."
        )
    return "op kunde inte läsa nyckeln. Är 1Password upplåst och platsen rätt?"


def las_nyckel(plats: str, miljo: Mapping[str, str]) -> str:
    svar = kor(("op", "read", plats), miljo=op_miljo(miljo))
    if svar.returncode != 0:
        raise Tokenfel(_lasfelets_text(miljo))
    return svar.stdout.decode()


def _hamta_token(jwt: str) -> str:
    try:
        with urllib.request.urlopen(tokenforfragan(jwt), timeout=TIDSGRANS_SEKUNDER) as svar:
            return las_token(svar.read().decode())
    except urllib.error.HTTPError as fel:
        raise Tokenfel(f"GitHub nekade att ge en token (HTTP {fel.code}).") from None
    except OSError:  # URLError och tidsgränser, både vid anslutning och läsning
        raise Tokenfel("GitHub gick inte att nå eller svarade inte i tid.") from None


def utdata(token: str, argument: list[str]) -> str:
    """Bara token för GitHubs API. Med `--git` också användarnamnet som git över HTTPS kräver."""
    return f"x-access-token:{token}" if "--git" in argument else token


def main() -> int:
    try:
        nyckel = las_nyckel(nyckelns_plats(os.environ), os.environ)
        jwt = signera(osignerad_jwt(int(time.time())), nyckel)
        print(utdata(_hamta_token(jwt), sys.argv[1:]))
    except Tokenfel as fel:
        print(f"agenttoken: {fel}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
