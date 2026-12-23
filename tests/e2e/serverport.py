"""Porten för den lokala testservern (T207, research R34, *End-to-end och CodeScene i
sandlådan*).

En autonom session får bara lyssna på porten som nono öppnar, och profilen ger sessionen
den i `DJPIGGVAR_E2E_PORT`. Utan variabeln tar servern en ledig port, som förut.
"""

from collections.abc import Mapping

VARIABEL = "DJPIGGVAR_E2E_PORT"
LEDIG_PORT = 0


def serverns_port(miljo: Mapping[str, str]) -> int:
    """Porten i `DJPIGGVAR_E2E_PORT`, eller 0 (en ledig port) när den saknas eller är tom."""
    varde = miljo.get(VARIABEL, "").strip()
    return int(varde) if varde else LEDIG_PORT
