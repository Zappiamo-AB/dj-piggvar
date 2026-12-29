"""Sajttesterna godtar allt innehåll som en redigerare får publicera (T411, US4-1, FR-029).

Publiceringen kör `tests/sajt` med `SAJT_DIST` mot bygget från Sanity, och ett test som bara
stämmer för ögonblicksbilden stoppar då en giltig ändring. Ägaren döpte om DJ Stig 2026-12-29, och
publiceringen stoppades av ett test med titeln hårdkodad.

Varje fall ändrar en kopia av ögonblicksbilden så som en redigerare kan göra i Studio, bygger
sajten och kör hela `tests/sajt` mot den i en egen process. `SAJT_INNEHALL` pekar ut innehållet,
så att fallen kan köras samtidigt. Testerna som bygger en egen sajt (`test_bygg_*`) läser inte
innehållet och utelämnas.
"""

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.bygg import Skripten, kor_bygget

ROT = Path(__file__).resolve().parents[2]
INNEHALL = ROT / "tests" / "data" / "innehall"
FORETAGET = ROT / "tests" / "data" / "foretag.toml"
SIDTYPERNA = ("sida", "eventtyp", "omrade")
Dokument = dict[str, Any]


def _las(katalog: Path, typ: str) -> Any:
    return json.loads((katalog / f"{typ}.json").read_text(encoding="utf-8"))


def _skriv(katalog: Path, typ: str, dokumenten: Any) -> None:
    text = json.dumps(dokumenten, ensure_ascii=False)
    (katalog / f"{typ}.json").write_text(text, encoding="utf-8")


def _omdopt_dj(katalog: Path) -> None:
    """Ägarens ändring 2026-12-29, med en ny slug."""
    (dj,) = _las(katalog, "dj")
    _skriv(katalog, "dj", [{**dj, "namn": "DJ Stigger64", "slug": "stigger64"}])


def _flera_djar(katalog: Path) -> None:
    """En DJ med samma foto som den första, och en utan foto och utan de valfria fälten. Namnet
    och texten har tecken som blir entiteter i HTML."""
    (dj,) = _las(katalog, "dj")
    med_foto = {**dj, "namn": 'Anna "Ann" & Bo', "slug": "anna-bo", "spelar_sedan": 2009}
    utan_foto = {
        "namn": " Test-DJ ",
        "slug": "test-dj",
        "uppdaterad": "2026-12-28",
        "kort_presentation": {"sv": 'Spelar "allt" & lite till, från R&B till schlager.\n'},
        "presentation": {
            "sv": "<p>Spelar &quot;allt&quot; &amp; lite till, från R&amp;B till schlager.</p>"
        },
        "ordning": 0,
    }
    _skriv(katalog, "dj", [dj, {**med_foto, "ordning": 2}, utan_foto])


def _ingen_dj(katalog: Path) -> None:
    _skriv(katalog, "dj", [])


def _ny_sida(sida: Dokument) -> Dokument:
    """Sidan med nya texter i alla fält, med platshållare, blanksteg runt texten och tecken som
    blir entiteter i HTML."""
    namn = sida["id"]
    sektioner = [
        {**sektion, "rubrik": {"sv": f"Ny sektion {plats} & mer"}}
        for plats, sektion in enumerate(sida["sektioner"])
    ]
    return {
        **sida,
        "uppdaterad": "2027-01-10",
        "titel": {"sv": f"Ny titel {namn} & {{pris:timmar}} timmar"},
        "beskrivning": {
            "sv": f'Ny "beskrivning" av {namn} & grundpaketet för {{pris:grundpaket}}.'
        },
        "rubrik": {"sv": f" Ny rubrik {namn} & {{pris:timmar}} timmar\n"},
        "ingress": {"sv": f'Ny "ingress" för {namn}, svar inom {{kontakt:svarstid}}.'},
        "sektioner": sektioner,
    }


def _ny_eventtyp(eventtyp: Dokument) -> Dokument:
    kort_text = {"sv": f"Ny text om {eventtyp['id']} & {{pris:grundpaket}}."}
    return {**_ny_sida(eventtyp), "kort_text": kort_text}


def _ny_fraga(fraga: Dokument) -> Dokument:
    return {**fraga, "fraga": {"sv": f'Ny "fråga" {fraga["ordning"]} & {{pris:timmar}} timmar?'}}


def _ny_tillvalstext(text: Dokument) -> Dokument:
    """Ett senare datum än sidorna, så att Utrustning och Pris och boka dateras efter texten."""
    beskrivning = {"sv": f"Ny text om {text['tillval_id']} & {{pris:tillval.toppar}}."}
    return {**text, "uppdaterad": "2027-02-10", "beskrivning": beskrivning}


NYA_TEXTER: dict[str, Callable[[Dokument], Dokument]] = {
    "sida": _ny_sida,
    "eventtyp": _ny_eventtyp,
    "omrade": _ny_sida,
    "fraga": _ny_fraga,
    "tillval_text": _ny_tillvalstext,
}


def _andrade_texter(katalog: Path) -> None:
    """Nya texter på alla sidor, fakta och ett senare datum för villkoren."""
    for typ, ny in NYA_TEXTER.items():
        _skriv(katalog, typ, [ny(dokument) for dokument in _las(katalog, typ)])
    villkor = _las(katalog, "bokningsvillkor")
    _skriv(katalog, "bokningsvillkor", {**villkor, "galler_fran": "2027-01-15"})
    siffror = [{"varde": "120", "etikett": {"sv": "bröllop & fester"}}]
    _skriv(katalog, "fakta", {"siffror": siffror, "kunder": [], "uppdaterad": "2027-03-10"})


def _utan_falten(dokument: Dokument, *falten: str) -> Dokument:
    return {falt: varde for falt, varde in dokument.items() if falt not in falten}


def _utan_valfria_texter(katalog: Path) -> None:
    """Sidor utan ingress och bild, eventtyper utan sektioner, och frågor utan F-skatten och
    svarstiden. Områdena behåller sina sektioner, eftersom bygget kräver 250 ord av dem."""
    for typ in SIDTYPERNA:
        _skriv(katalog, typ, [_utan_falten(s, "ingress", "bild") for s in _las(katalog, typ)])
    eventtyper = [_utan_falten(s, "sektioner") for s in _las(katalog, "eventtyp")]
    _skriv(katalog, "eventtyp", eventtyper)
    text = (katalog / "fraga.json").read_text(encoding="utf-8")
    text = text.replace("{foretag:f_skatt}", "Ja.").replace("{kontakt:svarstid}", "kort")
    (katalog / "fraga.json").write_text(text, encoding="utf-8")


ANDRINGARNA: dict[str, Callable[[Path], None]] = {
    "omdopt_dj": _omdopt_dj,
    "flera_djar": _flera_djar,
    "ingen_dj": _ingen_dj,
    "andrade_texter": _andrade_texter,
    "utan_valfria_texter": _utan_valfria_texter,
}


def _kor_sajttesterna(dist: Path, innehall: Path) -> subprocess.CompletedProcess[str]:
    miljo = {
        **os.environ,
        "SAJT_DIST": str(dist),
        "SAJT_INNEHALL": str(innehall),
        "DJPIGGVAR_FORETAG": str(FORETAGET),
    }
    val = ["-q", "-p", "no:cacheprovider", "-p", "no:xdist", "--no-cov", "--tb=line"]
    kommando = [sys.executable, "-m", "pytest", *val, "--ignore-glob=*/test_bygg_*", "tests/sajt"]
    return subprocess.run(
        kommando, cwd=ROT, env=miljo, capture_output=True, text=True, check=False, timeout=120
    )


@pytest.mark.scenario("001", "us4_s1")
@pytest.mark.parametrize("andringen", ANDRINGARNA)
def test_us4_s1_sajttesterna_godtar_redigerarens_andring(andringen: str, tmp_path: Path) -> None:
    innehall, dist = tmp_path / "innehall", tmp_path / "dist"
    shutil.copytree(INNEHALL, innehall)
    ANDRINGARNA[andringen](innehall)
    kor_bygget(
        utkatalog=dist,
        innehall_katalog=innehall,
        foretag_fil=FORETAGET,
        skripten=Skripten(kompilera_js=False),
    )

    korningen = _kor_sajttesterna(dist, innehall)

    assert korningen.returncode == 0, korningen.stdout[-4000:] + korningen.stderr[-1000:]
