"""Hämtar en kortlivad token för GitHub-appen `dj-piggvar-agent` (research R34 punkt 2).

En autonom session får aldrig se appens privata nyckel eller dess token. Skriptet körs därför
**utanför sandlådan**, av nonos proxy, som lägger på token på sessionens anrop till GitHub:

1. Den privata nyckeln läses från 1Password med `op read`. Den skrivs aldrig till disk.
   Ett tjänstekonto i miljön (`OP_SERVICE_ACCOUNT_TOKEN`) används inte, så att läsningen
   alltid kräver att ägaren godkänner med Touch ID.
2. Skriptet signerar en JWT med `openssl`. Den gäller i högst tio minuter.
3. GitHub byter JWT:n mot en token som gäller i en timme, bara för det här repot och utan rätt
   till arbetsflöden.

Token skrivs på stdout och ingenting annat. Nyckelns plats i 1Password står inte i repot, utan
i miljövariabeln `DJPIGGVAR_AGENT_NYCKEL` (`op://valv/objekt/fält`):

    DJPIGGVAR_AGENT_NYCKEL=op://... python3 scripts/agenttoken.py

Skriptet använder bara standardbiblioteket, så att det går att köra utan `uv sync`.
"""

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
TJANSTEKONTO_VARIABEL = "OP_SERVICE_ACCOUNT_TOKEN"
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


def signera(osignerad: str, nyckel: str) -> str:
    """Signerar med `openssl`. Nyckeln går genom ett rör och hamnar aldrig i en fil."""
    las_anda, skriv_anda = os.pipe()
    os.write(skriv_anda, nyckel.encode())
    os.close(skriv_anda)
    try:
        svar = subprocess.run(
            ("openssl", "dgst", "-sha256", "-sign", f"/dev/fd/{las_anda}"),
            input=osignerad.encode(),
            capture_output=True,
            pass_fds=(las_anda,),
            check=False,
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
    token = json.loads(svar).get("token")
    if not token:
        raise Tokenfel("GitHub svarade utan token.")
    return str(token)


def nyckelns_plats(miljo: Mapping[str, str]) -> str:
    plats = miljo.get(NYCKEL_VARIABEL, "")
    if not plats.startswith("op://"):
        raise Tokenfel(f"Sätt {NYCKEL_VARIABEL} till nyckelns plats i 1Password (op://...).")
    return plats


def op_miljo(miljo: Mapping[str, str]) -> dict[str, str]:
    """Miljön för `op` utan tjänstekonto, så att nyckeln bara går att läsa med Touch ID."""
    return {namn: varde for namn, varde in miljo.items() if namn != TJANSTEKONTO_VARIABEL}


def _las_nyckel(plats: str) -> str:
    svar = subprocess.run(
        ("op", "read", plats),
        capture_output=True,
        text=True,
        check=False,
        env=op_miljo(os.environ),
    )
    if svar.returncode != 0:
        raise Tokenfel("op kunde inte läsa nyckeln. Är 1Password upplåst och platsen rätt?")
    return svar.stdout


def _hamta_token(jwt: str) -> str:
    try:
        with urllib.request.urlopen(tokenforfragan(jwt), timeout=TIDSGRANS_SEKUNDER) as svar:
            return las_token(svar.read().decode())
    except urllib.error.HTTPError as fel:
        raise Tokenfel(f"GitHub nekade att ge en token (HTTP {fel.code}).") from None
    except urllib.error.URLError:
        raise Tokenfel("GitHub gick inte att nå.") from None


def main() -> int:
    try:
        nyckel = _las_nyckel(nyckelns_plats(os.environ))
        jwt = signera(osignerad_jwt(int(time.time())), nyckel)
        print(_hamta_token(jwt))
    except Tokenfel as fel:
        print(f"agenttoken: {fel}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
