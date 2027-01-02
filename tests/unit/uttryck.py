"""En liten tolk för GitHub Actions uttryck `${{ ... }}`, för testerna av arbetsflödena (T114).

Testerna räknar ut vad ett uttryck blir för en viss miljö, till exempel concurrency-gruppen
eller mottagarna av felmejlet, i stället för att jämföra uttryckets text. Tolken klarar det
arbetsflödena använder: strängar inom `'...'`, sökvägar som `inputs.miljo` och `vars.X`,
`==`, `!=`, `!`, `&&`, `||`, parenteser, `contains(samling, värde)`, listor med `*`, som
`github.event.pull_request.labels.*.name`, och statusfunktioner utan argument, som `failure()`.
Statusfunktionernas värden står i kontexten under `funktioner`, och en funktion som inte finns där
är ett fel i testet. Som i GitHub Actions:

- ett värde som saknas är tomt (`''`),
- `a && b` ger `b` om `a` är sant och annars `a`, och `a || b` ger `a` om `a` är sant och
  annars `b`,
- `==` och `!=` jämför strängar utan hänsyn till skiftläge,
- en tom sträng och `false` är falska,
- `contains` söker ett helt värde i en lista och en del av texten i en sträng, utan hänsyn till
  skiftläge.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

Varde = str | bool | list[str]
UTTRYCK = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
TECKEN = re.compile(r"\s*('(?:[^']|'')*'|&&|\|\||==|!=|!|\(|\)|,|[A-Za-z_][\w.*-]*)")


def _tecknen(text: str) -> list[str]:
    tecken: list[str] = TECKEN.findall(text)
    return tecken


def _sant(varde: Varde) -> bool:
    return varde not in ("", False)


def _som_text(varde: Varde) -> str:
    if isinstance(varde, bool):
        return "true" if varde else "false"
    return "Array" if isinstance(varde, list) else varde


def _innehaller(samling: Varde, sokt: Varde) -> bool:
    """`contains(samling, sokt)`."""
    text = _som_text(sokt).lower()
    if isinstance(samling, list):
        return text in [varde.lower() for varde in samling]
    return text in _som_text(samling).lower()


def _delen(nod: Any, del_: str) -> Any:
    """Nästa del av en sökväg. I en lista, före eller efter `*`, hämtas delen ur varje värde."""
    if isinstance(nod, list):
        return nod if del_ == "*" else [_delen(varde, del_) for varde in nod]
    return nod.get(del_, "") if isinstance(nod, Mapping) else ""


def _sla_upp(kontext: Mapping[str, Any], sokvag: str) -> Varde:
    nod: Any = kontext
    for del_ in sokvag.split("."):
        nod = _delen(nod, del_)
    return nod if isinstance(nod, bool | list) else str(nod)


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

    def _contains(self) -> Varde:
        self._ta()
        samling = self.eller()
        assert self._ta() == ",", "contains ska ha två argument"
        sokt = self.eller()
        assert self._ta() == ")", "contains ska ha två argument"
        return _innehaller(samling, sokt)

    def _funktion(self, namn: str) -> Varde:
        """`contains`, eller en statusfunktion utan argument med värdet ur kontexten."""
        if namn == "contains":
            return self._contains()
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
