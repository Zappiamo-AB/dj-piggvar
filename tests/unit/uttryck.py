"""En liten tolk för GitHub Actions uttryck `${{ ... }}`, för testerna av arbetsflödena (T114).

Testerna räknar ut vad ett uttryck blir för en viss miljö, till exempel concurrency-gruppen
eller mottagarna av felmejlet, i stället för att jämföra uttryckets text. Tolken klarar det
arbetsflödena använder: strängar inom `'...'`, sökvägar som `inputs.miljo` och `vars.X`,
`==`, `!=`, `!`, `&&`, `||`, parenteser och statusfunktioner utan argument, som `failure()`.
Funktionernas värden står i kontexten under `funktioner`, och en funktion som inte finns där är
ett fel i testet. Som i GitHub Actions:

- ett värde som saknas är tomt (`''`),
- `a && b` ger `b` om `a` är sant och annars `a`, och `a || b` ger `a` om `a` är sant och
  annars `b`,
- `==` och `!=` jämför strängar utan hänsyn till skiftläge,
- en tom sträng och `false` är falska.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

Varde = str | bool
UTTRYCK = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
TECKEN = re.compile(r"\s*('(?:[^']|'')*'|&&|\|\||==|!=|!|\(|\)|[A-Za-z_][\w.-]*)")


def _tecknen(text: str) -> list[str]:
    tecken: list[str] = TECKEN.findall(text)
    return tecken


def _sant(varde: Varde) -> bool:
    return varde not in ("", False)


def _som_text(varde: Varde) -> str:
    if isinstance(varde, bool):
        return "true" if varde else "false"
    return varde


def _sla_upp(kontext: Mapping[str, Any], sokvag: str) -> Varde:
    nod: Any = kontext
    for del_ in sokvag.split("."):
        nod = nod.get(del_, "") if isinstance(nod, Mapping) else ""
    return nod if isinstance(nod, bool) else str(nod)


@dataclass
class _Tolk:
    tecken: list[str]
    kontext: Mapping[str, Any]
    plats: int = field(default=0)

    def _nasta(self) -> str:
        return self.tecken[self.plats] if self.plats < len(self.tecken) else ""

    def _ta(self) -> str:
        tecken = self._nasta()
        self.plats += 1
        return tecken

    def eller(self) -> Varde:
        varde = self.och()
        while self._nasta() == "||":
            self._ta()
            hoger = self.och()
            varde = varde if _sant(varde) else hoger
        return varde

    def och(self) -> Varde:
        varde = self.jamforelse()
        while self._nasta() == "&&":
            self._ta()
            hoger = self.jamforelse()
            varde = hoger if _sant(varde) else varde
        return varde

    def jamforelse(self) -> Varde:
        vanster = self.enkel()
        if self._nasta() not in ("==", "!="):
            return vanster
        lika = self._ta() == "=="
        hoger = self.enkel()
        return (_som_text(vanster).lower() == _som_text(hoger).lower()) == lika

    def enkel(self) -> Varde:
        tecken = self._ta()
        if tecken == "!":
            return not _sant(self.enkel())
        if tecken == "(":
            return self._inom_parentes()
        if self._nasta() == "(":
            return self._funktion(tecken)
        return self._varde(tecken)

    def _inom_parentes(self) -> Varde:
        varde = self.eller()
        assert self._ta() == ")", "parentesen stängs inte"
        return varde

    def _funktion(self, namn: str) -> Varde:
        """En statusfunktion utan argument, med värdet ur kontexten."""
        funktioner: Mapping[str, bool] = self.kontext.get("funktioner", {})
        assert namn in funktioner, f"tolken klarar inte funktionen {namn}"
        self._ta()
        assert self._ta() == ")", f"tolken klarar inte argument till {namn}"
        return funktioner[namn]

    def _varde(self, tecken: str) -> Varde:
        if tecken.startswith("'"):
            return tecken[1:-1].replace("''", "'")
        if tecken in ("true", "false"):
            return tecken == "true"
        return _sla_upp(self.kontext, tecken)


def berakna(uttryck: str, kontext: Mapping[str, Any]) -> Varde:
    """Värdet av uttrycket inuti `${{ }}`."""
    return _Tolk(_tecknen(uttryck), kontext).eller()


def fyll_i(text: object, kontext: Mapping[str, Any]) -> str:
    """Texten med varje `${{ ... }}` utbytt mot sitt värde."""
    return UTTRYCK.sub(lambda traff: _som_text(berakna(traff.group(1), kontext)), str(text))
