"""Den driftsatta sajten för röktesterna (T150). Bara standardbiblioteket, inga nya beroenden."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, timedelta
from email.message import Message


@dataclass(frozen=True)
class Svar:
    status: int
    huvuden: Message
    text: str


class _FoljInte(urllib.request.HTTPRedirectHandler):
    """Lämnar omdirigeringen som ett svar, så att testet ser vart den leder."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


def grundpaketet_i_linkoping() -> dict[str, object]:
    """Prisförfrågan i US1-1: 3 timmar, inga tillval, Linköping."""
    return {
        "eventtyp": "privatfest",
        "datum": (date.today() + timedelta(days=60)).isoformat(),
        "starttid": "20:00",
        "timmar": 3,
        "postnummer": "582 22",
        "tillval": [],
    }


class Sajt:
    """Den driftsatta sajten, som röktesterna hämtar sidor från och skickar anrop till."""

    def __init__(self, adress: str) -> None:
        self.adress = adress.rstrip("/")

    def hamta(self, sokvag: str) -> Svar:
        return self._oppna(urllib.request.Request(self.adress + sokvag))

    def hamta_utan_att_folja(self, sokvag: str) -> Svar:
        """Första svaret från adressen, även när det är en omdirigering."""
        return self._oppna(urllib.request.Request(self.adress + sokvag), _FoljInte())

    def hamta_over_http(self, sokvag: str) -> Svar:
        """Första svaret från samma värd över HTTP i stället för HTTPS."""
        adress = "http://" + self.adress.removeprefix("https://")
        return self._oppna(urllib.request.Request(adress + sokvag), _FoljInte())

    def skicka_json(self, sokvag: str, data: dict[str, object]) -> Svar:
        forfragan = urllib.request.Request(
            self.adress + sokvag,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        return self._oppna(forfragan)

    @staticmethod
    def _oppna(forfragan: urllib.request.Request, *hanterare: urllib.request.BaseHandler) -> Svar:
        oppnare = urllib.request.build_opener(*hanterare)
        try:
            with oppnare.open(forfragan, timeout=20) as svar:
                return Svar(svar.status, svar.headers, svar.read().decode("utf-8"))
        except urllib.error.HTTPError as fel:  # ett svar med felkod är också ett svar
            return Svar(fel.code, fel.headers, fel.read().decode("utf-8"))
