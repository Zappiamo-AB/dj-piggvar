"""Läser datumet bokningsvillkoren gäller från ur webbplatsens `/bokningsvillkor.json` (T244).

Bygget skriver filen från CMS-dokumentet `bokningsvillkor` (contracts/sajt.md), så att datumet i
bekräftelsen följer CMS:et utan ny driftsättning. Hämtningen går att ersätta, så att varken
tester eller den lokala servern behöver nätverk.
"""

import json
import urllib.request
from collections.abc import Callable
from datetime import date

from djpiggvar.utskick.tillampning.portar import VillkorEjLasbart

SOKVAG = "/bokningsvillkor.json"
TIDSGRANS_SEKUNDER = 5


def hamta_fran_webben(adress: str) -> bytes:
    """Hämtar adressen med HTTPS. Kastar `OSError` om det inte går."""
    if not adress.startswith("https://"):
        raise OSError(f"Bara HTTPS-adresser hämtas: {adress}")
    with urllib.request.urlopen(adress, timeout=TIDSGRANS_SEKUNDER) as svar:
        kropp: bytes = svar.read()
    return kropp


class WebbplatsVillkor:
    def __init__(self, bas_url: str, hamta: Callable[[str], bytes] = hamta_fran_webben) -> None:
        self._adress = bas_url + SOKVAG
        self._hamta = hamta

    def galler_fran(self) -> date:
        try:
            data = json.loads(self._hamta(self._adress))
            return date.fromisoformat(data["galler_fran"])
        except (OSError, ValueError, KeyError, TypeError) as fel:
            raise VillkorEjLasbart(f"Kunde inte läsa {self._adress}: {fel}") from fel
