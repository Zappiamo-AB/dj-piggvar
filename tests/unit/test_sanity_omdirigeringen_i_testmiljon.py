"""Testet av omdirigeringen i testmiljön kontrollerar adressen i samma svar som gav 301 (T434,
issue #243).

Markeringen som ger 301 skrivs sist i publiceringen (research R63), och CloudFronts noder kan ha
den förra sidan i cachen olika länge. Ett svar utan omdirigering kan därför komma både före och
efter det första svaret med 301. Här körs testet för US4-7 utan nät, med svar som provet bestämmer.
Svaret utan omdirigering är 404 i provet, men testet skiljer bara på 301 och andra svar.
"""

import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from itertools import chain, repeat
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sanity"))

import test_us4_testmiljo as testmiljon
from klient import Klient
from korningar import Actions, Korning

DJ = testmiljon.DjITestmiljon("prov-dj", "Prov-DJ", "prov-dj", "En DJ i provet.")
SIDAN_SAKNAS = testmiljon.Svar(404, None, "")


def _omdirigering(plats: str) -> testmiljon.Svar:
    return testmiljon.Svar(301, plats, "")


@dataclass(frozen=True)
class KlientUtanNat(Klient):
    avpublicerade: list[str] = field(default_factory=list)

    def avpublicera(self, id_: str) -> None:
        self.avpublicerade.append(id_)


class ActionsUtanKorningar(Actions):
    def alla_korningar(self, sedan: datetime) -> list[Korning]:
        return []


def _kor_testet(
    monkeypatch: pytest.MonkeyPatch, *svaren: testmiljon.Svar, sekunder: float = 60
) -> None:
    """Kör testet för US4-7 när DJ-sidan ger svaren i tur och ordning. Det sista upprepas."""
    kommande: Iterator[testmiljon.Svar] = chain(svaren, repeat(svaren[-1]))
    klient = KlientUtanNat("projekt", "token")

    def hamta(sokvag: str) -> testmiljon.Svar:
        assert klient.avpublicerade == [DJ.id_]
        assert sokvag == "/dj/prov-dj/"
        return next(kommande)

    monkeypatch.setattr(testmiljon, "_hamta", hamta)
    monkeypatch.setattr(testmiljon, "INTERVALL", 0)
    monkeypatch.setattr(testmiljon, "TIO_MINUTER", sekunder)
    testmiljon.test_us4_s7_avpublicerad_dj_omdirigeras(
        klient, ActionsUtanKorningar("exempel/repo", "token"), DJ
    )


def test_404_fore_och_efter_omdirigeringen_faller_inte_testet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _kor_testet(monkeypatch, SIDAN_SAKNAS, _omdirigering("/om-oss/"), SIDAN_SAKNAS)


def test_en_omdirigering_till_en_annan_adress_faller_testet_direkt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Det första svaret med 301 avgör, även om nästa svar skulle ha rätt adress."""
    with pytest.raises(AssertionError, match="/fel-adress/"):
        _kor_testet(
            monkeypatch, SIDAN_SAKNAS, _omdirigering("/fel-adress/"), _omdirigering("/om-oss/")
        )


def test_en_omdirigering_som_saknas_faller_testet(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(TimeoutError):
        _kor_testet(monkeypatch, SIDAN_SAKNAS, sekunder=0)
