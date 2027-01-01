"""`scripts/skapa_certifikat.sh` återanvänder bara ett certifikat med exakt samma namn (T451,
research R63, *Den gamla adressen*).

Certifikatet som produktionen hade före T451 har samma huvudnamn som det nya, men också
djpiggvar.zappiamo.se. ACM förnyar bara ett certifikat när alla namnen kan valideras, så skriptet
ska begära ett nytt. Skriptet körs med en låtsad `aws` (`latsad_acm.py`).
"""

import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import latsad_acm
from latsad_acm import Certifikat

SKRIPTET = Path(__file__).resolve().parents[2] / "scripts" / "skapa_certifikat.sh"
NAMNEN = ["djpiggvar.se", "www.djpiggvar.se"]
DEN_GAMLA_ADRESSEN = "djpiggvar.zappiamo.se"
DET_GAMLA = Certifikat("arn:det-gamla", [*NAMNEN, DEN_GAMLA_ADRESSEN])
TESTMILJONS_NAMN = "test.djpiggvar.zappiamo.se"
LATSAD_AWS = """#!{python}
import sys
from pathlib import Path
sys.path.insert(0, {katalog!r})
import latsad_acm
sys.exit(latsad_acm.kor(Path({fil!r}), sys.argv[1:]))
"""


@dataclass(frozen=True)
class Korning:
    """Certifikaten som skriptet begärde, och det som det skrev ut."""

    begarda: list[Certifikat]
    utskriften: str

    def namnen(self) -> list[list[str]]:
        """Namnen i varje begärt certifikat, sorterade."""
        return [sorted(certifikat.namnen) for certifikat in self.begarda]


Kor = Callable[..., Korning]


def _skapa_kommando(fil: Path, skript: str) -> None:
    fil.write_text(skript, encoding="utf-8")
    fil.chmod(0o755)


@pytest.fixture
def kor(tmp_path: Path) -> Kor:
    """Kör skriptet när certifikaten finns i ACM. `domaner` blir miljövariabeln `DOMANER`."""
    fil = tmp_path / "certifikaten.json"
    katalog = str(Path(__file__).resolve().parent)
    latsad = LATSAD_AWS.format(python=sys.executable, katalog=katalog, fil=str(fil))
    _skapa_kommando(tmp_path / "aws", latsad)
    _skapa_kommando(tmp_path / "sleep", "#!/bin/sh\n")

    def _kor(*finns: Certifikat, domaner: str | None = None) -> Korning:
        latsad_acm.spara(fil, list(finns))
        miljo = {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
        if domaner:
            miljo["DOMANER"] = domaner
        svaret = subprocess.run(
            ["bash", str(SKRIPTET)], env=miljo, check=True, stdout=subprocess.PIPE, text=True
        )
        return Korning(latsad_acm.las(fil)[len(finns) :], svaret.stdout)

    return _kor


def test_utan_certifikat_begars_ett_for_djpiggvar_se_och_www(kor: Kor) -> None:
    (begart,) = kor().begarda

    assert begart.namnen[0] == "djpiggvar.se"
    assert sorted(begart.namnen) == NAMNEN


@pytest.mark.parametrize(
    "namnen",
    [NAMNEN, ["www.djpiggvar.se", "djpiggvar.se"]],
    ids=["samma_ordning", "omvand_ordning"],
)
@pytest.mark.parametrize("status", ["ISSUED", "PENDING_VALIDATION"])
def test_ett_certifikat_med_samma_namn_ateranvands(
    namnen: list[str], status: str, kor: Kor
) -> None:
    korningen = kor(Certifikat("arn:samma-namn", namnen, status))

    assert korningen.begarda == []
    assert "arn:samma-namn" in korningen.utskriften


@pytest.mark.parametrize(
    "namnen",
    [
        DET_GAMLA.namnen,
        ["djpiggvar.se"],
        ["djpiggvar.se", DEN_GAMLA_ADRESSEN],
    ],
    ids=["fler", "farre", "lika_manga_men_andra"],
)
def test_ett_certifikat_med_andra_namn_ateranvands_inte(namnen: list[str], kor: Kor) -> None:
    korningen = kor(Certifikat("arn:andra-namn", namnen))

    assert korningen.namnen() == [NAMNEN]
    assert "arn:andra-namn" not in korningen.utskriften


def test_ratt_certifikat_valjs_nar_det_gamla_finns_kvar(kor: Kor) -> None:
    """Båda finns tills det gamla har tagits bort ur ACM."""
    korningen = kor(DET_GAMLA, Certifikat("arn:det-nya", NAMNEN))

    assert korningen.begarda == []
    assert "arn:det-nya" in korningen.utskriften
    assert DET_GAMLA.arn not in korningen.utskriften


def test_en_begaran_som_har_gatt_ut_ateranvands_inte(kor: Kor) -> None:
    korningen = kor(Certifikat("arn:utgangen", NAMNEN, "VALIDATION_TIMED_OUT"))

    assert korningen.namnen() == [NAMNEN]


def test_testmiljons_namn_begars_med_domaner(kor: Kor) -> None:
    korningen = kor(DET_GAMLA, domaner=TESTMILJONS_NAMN)

    assert korningen.namnen() == [[TESTMILJONS_NAMN]]


# --- Token för begäran ---
#
# Två begäranden med samma token inom en timme är samma begäran för ACM.


def _token(kor: Kor, domaner: str) -> str:
    (begart,) = kor(domaner=domaner).begarda
    return begart.token


@pytest.mark.parametrize(
    "domaner",
    ["djpiggvar.se www.djpiggvar.se", TESTMILJONS_NAMN, f"{'lang-' * 10}adress.exempel.se"],
    ids=["produktionen", "testmiljon", "langt_namn"],
)
def test_token_har_hogst_32_bokstaver_och_siffror(domaner: str, kor: Kor) -> None:
    """ACM nekar en längre token och andra tecken."""
    assert re.fullmatch(r"[A-Za-z0-9]{1,32}", _token(kor, domaner))


def test_token_skiljer_namnlistor_med_samma_forsta_namn(kor: Kor) -> None:
    listorna = [" ".join(DET_GAMLA.namnen), " ".join(NAMNEN), "djpiggvar.se"]

    assert len({_token(kor, domaner) for domaner in listorna}) == len(listorna)


def test_token_ar_densamma_for_samma_namn_i_annan_ordning(kor: Kor) -> None:
    ordningarna = ["djpiggvar.se www.djpiggvar.se", "www.djpiggvar.se djpiggvar.se"]

    assert len({_token(kor, domaner) for domaner in ordningarna}) == 1
