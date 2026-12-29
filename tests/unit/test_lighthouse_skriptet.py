"""`scripts/lighthouse.sh` installerar Chromium och kör Lighthouse på en sida per sidtyp i `dist/`
(T409, FR-029, research R19 punkt 3 och R61 punkt 2).

`publicera.yml` och `scripts/bygg_med_reserv.sh` kör skriptet, så att det senaste innehållet
klarar samma kontroll i en publicering och i en driftsättning. DJ-sidan är den första i `dist/dj/`,
eftersom DJ:arna kommer och går. Testerna kör en kopia av skriptet i en egen arbetskatalog med
låtsade `uv` och `npx`, som skriver upp sina anrop.
"""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "lighthouse.sh"
GRANS_SEKUNDER = 60
CHROMIUM = "/exempel/chromium"
INSTALLATIONEN = "playwright install"
MATNINGEN = "lhci autorun"
SIDORNA = [
    "index.html",
    "pris-och-boka/index.html",
    "brollop/index.html",
    "dj-linkoping-och-ostergotland/index.html",
    "om-oss/index.html",
    "vanliga-fragor/index.html",
    "utrustning/index.html",
    "kontakt/index.html",
    "bokningsvillkor/index.html",
    "integritet/index.html",
    "404.html",
]
"""En sida per sidtyp, utom DJ-sidan."""
DJ_SIDORNA = ("dj/anna/index.html", "dj/stig/index.html")
"""DJ Anna kommer före DJ Stig."""
LATSAT_KOMMANDO = """#!{python}
import json, os, sys
from pathlib import Path

texten = " ".join([Path(sys.argv[0]).name, *sys.argv[1:]])
with open(os.environ["LOGGEN"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps([texten, os.environ.get("CHROME_PATH", "")]) + "\\n")
if os.environ["FALLERAR"] and os.environ["FALLERAR"] in texten:
    sys.exit(1)
if "-c" in sys.argv:
    print("{chromium}")
"""


@dataclass(frozen=True)
class Utfall:
    """Skriptets status, och varje anrop med värdet på `CHROME_PATH`."""

    status: int
    anropen: list[tuple[str, str]]

    def med(self, text: str) -> list[tuple[str, str]]:
        return [anrop for anrop in self.anropen if text in anrop[0]]


def _skapa_arbetskatalogen(rot: Path, dj_sidorna: tuple[str, ...]) -> Path:
    arbetskatalog = rot / "arbete"
    (arbetskatalog / "scripts").mkdir(parents=True)
    assert SKRIPTET.is_file(), "scripts/lighthouse.sh saknas"
    shutil.copy(SKRIPTET, arbetskatalog / "scripts" / SKRIPTET.name)
    for sida in (*SIDORNA, *dj_sidorna):
        fil = arbetskatalog / "dist" / sida
        fil.parent.mkdir(parents=True, exist_ok=True)
        fil.touch()
    return arbetskatalog


def _skapa_kommandona(rot: Path) -> Path:
    katalog = rot / "bin"
    katalog.mkdir()
    for namn in ("uv", "npx"):
        fil = katalog / namn
        skript = LATSAT_KOMMANDO.format(python=sys.executable, chromium=CHROMIUM)
        fil.write_text(skript, encoding="utf-8")
        fil.chmod(0o755)
    return katalog


def _kor(rot: Path, fallerar: str = "", dj_sidorna: tuple[str, ...] = DJ_SIDORNA) -> Utfall:
    arbetskatalog = _skapa_arbetskatalogen(rot, dj_sidorna)
    loggen = rot / "logg"
    loggen.touch()
    svar = subprocess.run(
        ["bash", f"scripts/{SKRIPTET.name}"],
        cwd=arbetskatalog,
        env={
            "PATH": f"{_skapa_kommandona(rot)}{os.pathsep}{os.environ['PATH']}",
            "LOGGEN": str(loggen),
            "FALLERAR": fallerar,
        },
        timeout=GRANS_SEKUNDER,
        check=False,
    )
    rader = loggen.read_text(encoding="utf-8").splitlines()
    return Utfall(svar.returncode, [tuple(json.loads(rad)) for rad in rader])


def _adresserna(utfallet: Utfall) -> list[str]:
    """Adresserna som Lighthouse mäter, i bokstavsordning. Tom när Lighthouse inte kördes."""
    orden = [ord_ for anropet, _ in utfallet.med(MATNINGEN) for ord_ in anropet.split()]
    return sorted(ord_ for ord_ in orden if ord_.startswith("--collect.url="))


def _adresser_till(sidorna: list[str]) -> list[str]:
    return sorted(f"--collect.url=http://localhost/{sida}" for sida in sidorna)


def test_lighthouse_kors_pa_en_sida_per_sidtyp(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path)

    assert utfallet.status == 0
    assert _adresserna(utfallet) == _adresser_till([*SIDORNA, DJ_SIDORNA[0]])


def test_utan_dj_kors_lighthouse_pa_de_andra_sidorna(tmp_path: Path) -> None:
    """När ingen DJ är publicerad finns inte dist/dj (T372). De andra elva sidorna mäts ändå, och
    ingen tom adress (`http://localhost/`) står i stället för DJ-sidan."""
    utfallet = _kor(tmp_path, dj_sidorna=())

    assert _adresserna(utfallet) == _adresser_till(SIDORNA)
    assert utfallet.status == 0


def test_lighthouse_anvander_chromium_som_skriptet_installerar(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path)
    (installationen,) = utfallet.med(INSTALLATIONEN)
    (matningen,) = utfallet.med(MATNINGEN)

    assert "chromium" in installationen[0]
    assert utfallet.anropen.index(installationen) < utfallet.anropen.index(matningen)
    assert matningen[1] == CHROMIUM


def test_lhci_hamtas_inte_fran_registret(tmp_path: Path) -> None:
    ((matningen, _),) = _kor(tmp_path).med(MATNINGEN)

    assert matningen.startswith("npx --no-install lhci")


@pytest.mark.parametrize("fallerar", [INSTALLATIONEN, MATNINGEN], ids=["chromium", "sidorna"])
def test_skriptet_fallerar_nar_ett_steg_fallerar(fallerar: str, tmp_path: Path) -> None:
    utfallet = _kor(tmp_path, fallerar)

    assert utfallet.med(fallerar)
    assert utfallet.status != 0
