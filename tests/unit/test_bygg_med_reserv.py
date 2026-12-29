"""`scripts/bygg_med_reserv.sh <reservfil>` bygger sajten från den första källan som fungerar
(T409, FR-029, research R61 punkt 1 och 2).

Det senaste innehållet fungerar när bygget, sajttesterna och Lighthouse går igenom, och reserven
när bygget och sajttesterna gör det. Skriptet provar `sanity` och sedan `reserv`, och skriver
källan som `kallan=...` till `$GITHUB_OUTPUT`. Fungerar ingen skriver det `kallan=ingen` och
avslutas ändå med 0, så att servern driftsätts. Utan `SANITY_PROJEKT_ID` byggs ögonblicksbilden,
som förut.

Testerna kör en kopia av skriptet i en egen arbetskatalog med ett låtsat `uv`, som gör det som
`uv run python -m djpiggvar.ingangar.bygg` och `uv run pytest tests/sajt` gör: bygget skriver
`dist/`, svaren från Sanity och innehållsfelet, och sajttesterna prövar det som ligger i `dist/`
när `SAJT_DIST` pekar dit. `scripts/lighthouse.sh`, som prövas i `test_lighthouse_skriptet.py`, är
också låtsat.

Det låtsade bygget använder bildcachen som det riktiga (punkt 4): en bild hämtas ur
`build/bildcachen/` eller från Sanity, och bilder som innehållet inte använder rensas ur cachen. En
bild som är borttagen i Sanity finns bara i cachen.
"""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "bygg_med_reserv.sh"
RESERVEN = "build/reserven.json"
SANITYS_FEL = "Fel i det senaste innehållet"
RESERVENS_FEL = "Fel i reserven"
GAMMALT_FEL = "Fel från ett tidigare bygge"
GRANS_SEKUNDER = 60
BILDCACHEN = Path("build") / "bildcachen"
GEMENSAM, NY, GAMMAL = "gemensam", "ny", "gammal"
"""Bilden i både det senaste innehållet och reserven, den nya och den som är borttagen i Sanity."""

LATSAD_UV = """#!{python}
import json, os, shutil, sys
from pathlib import Path

argument = sys.argv[1:]
planen = json.loads(os.environ["PLANEN"])
with open(os.environ["LOGGEN"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps(argument) + "\\n")


def bilderna(kallan):
    # Hämtar innehållets bilder till cachen och rensar de andra. Falskt om en bild saknas.
    cachen = Path("build/bildcachen")
    anvanda = [cachen / namn / "nyckeln" for namn in planen["bilder"].get(kallan, [])]
    for katalog in anvanda:
        if not katalog.is_dir() and katalog.parent.name in planen["borttagna"]:
            return False
        katalog.mkdir(parents=True, exist_ok=True)
        (katalog / "bild.jpg").touch()
    for katalog in cachen.glob("*/*"):
        if katalog not in anvanda:
            shutil.rmtree(katalog)
    return True


def bygget():
    kallan = argument[argument.index("--innehall") + 1]
    if kallan == "reserv" and not Path(argument[argument.index("--reserv") + 1]).is_file():
        return 1
    Path("build").mkdir(exist_ok=True)
    if kallan in planen["innehallsfel"]:
        Path("build/innehallsfel.txt").write_text(planen["innehallsfel"][kallan])
        return 1
    if kallan in planen["byggfel"] or not bilderna(kallan):
        return 1
    Path("dist").mkdir(exist_ok=True)
    Path("dist/kallan.txt").write_text(kallan)
    return 0


def sajttesterna():
    kallan = Path(os.environ.get("SAJT_DIST", "saknas"), "kallan.txt").read_text()
    return 1 if kallan == "ogonblicksbild" or kallan in planen["sajtfel"] else 0


if "djpiggvar.ingangar.bygg" in argument:
    sys.exit(bygget())
if "tests/sajt" in argument:
    sys.exit(sajttesterna())
"""
"""Sajttesterna fallerar för ögonblicksbilden, eftersom `build/innehall/` saknas då."""

LATSAD_LIGHTHOUSE = """#!{python}
import json, os, sys
from pathlib import Path

kallan = Path("dist/kallan.txt").read_text()
with open(os.environ["LOGGEN"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps(["lighthouse.sh", kallan]) + "\\n")
sys.exit(1 if json.loads(os.environ["PLANEN"])["lighthousefel"] else 0)
"""


@dataclass(frozen=True)
class Forutsattningar:
    """Källorna som inte går att bygga eller inte klarar kontrollerna, och det som finns."""

    innehallsfel: tuple[tuple[str, str], ...] = ()
    byggfel: tuple[str, ...] = ()
    sajtfel: tuple[str, ...] = ()
    lighthousefel: bool = False
    bilder: tuple[tuple[str, tuple[str, ...]], ...] = ()
    cachen: tuple[str, ...] = ()
    reserven_finns: bool = True
    gammalt_fel: bool = False
    projekt_id: str = "abc123xy"

    def planen(self) -> str:
        return json.dumps(
            {
                "innehallsfel": dict(self.innehallsfel),
                "byggfel": self.byggfel,
                "sajtfel": self.sajtfel,
                "lighthousefel": self.lighthousefel,
                "bilder": dict(self.bilder),
                "borttagna": [GAMMAL],
            }
        )


@dataclass(frozen=True)
class Utfall:
    status: int
    utdata: str
    arbetskatalog: Path
    anropen: list[list[str]]

    def dist(self) -> str:
        """Källan som `dist/` byggdes från."""
        return (self.arbetskatalog / "dist" / "kallan.txt").read_text(encoding="utf-8")

    def innehallsfelet(self) -> str | None:
        """Felet som felmejlet skickar, eller `None` när filen saknas."""
        fil = self.arbetskatalog / "build" / "innehallsfel.txt"
        return fil.read_text(encoding="utf-8") if fil.is_file() else None

    def byggda_kallor(self) -> list[str]:
        """Källorna som bygget provade, i ordning."""
        byggen = [anrop for anrop in self.anropen if "--innehall" in anrop]
        return [anrop[anrop.index("--innehall") + 1] for anrop in byggen]

    def matta_med_lighthouse(self) -> list[str]:
        """Källorna som Lighthouse körde på."""
        return [anrop[1] for anrop in self.anropen if anrop[0] == "lighthouse.sh"]

    def cachen(self) -> list[str]:
        """Alla filer i bildcachen."""
        cachen = self.arbetskatalog / BILDCACHEN
        return sorted(str(f.relative_to(cachen)) for f in cachen.rglob("*") if f.is_file())


def _bildfil(namn: str) -> str:
    """Bildens fil i cachen, `<namn>/<nyckel>/<fil>` som i det riktiga bygget."""
    return f"{namn}/nyckeln/bild.jpg"


def _fyll_cachen(arbetskatalog: Path, bilderna: tuple[str, ...]) -> None:
    for namn in bilderna:
        fil = arbetskatalog / BILDCACHEN / _bildfil(namn)
        fil.parent.mkdir(parents=True)
        fil.touch()


def _skapa_kommandot(fil: Path, skript: str) -> None:
    fil.write_text(skript.format(python=sys.executable), encoding="utf-8")
    fil.chmod(0o755)


def _skapa_arbetskatalogen(rot: Path, forutsattningar: Forutsattningar) -> Path:
    arbetskatalog = rot / "arbete"
    (arbetskatalog / "scripts").mkdir(parents=True)
    (arbetskatalog / "build").mkdir()
    assert SKRIPTET.is_file(), "scripts/bygg_med_reserv.sh saknas"
    shutil.copy(SKRIPTET, arbetskatalog / "scripts" / SKRIPTET.name)
    _skapa_kommandot(arbetskatalog / "scripts" / "lighthouse.sh", LATSAD_LIGHTHOUSE)
    _fyll_cachen(arbetskatalog, forutsattningar.cachen)
    if forutsattningar.reserven_finns:
        (arbetskatalog / RESERVEN).write_text("{}", encoding="utf-8")
    if forutsattningar.gammalt_fel:
        (arbetskatalog / "build" / "innehallsfel.txt").write_text(GAMMALT_FEL, encoding="utf-8")
    return arbetskatalog


def _skapa_uv(rot: Path) -> Path:
    katalog = rot / "bin"
    katalog.mkdir()
    _skapa_kommandot(katalog / "uv", LATSAD_UV)
    return katalog


def _kor(rot: Path, forutsattningar: Forutsattningar) -> Utfall:
    arbetskatalog = _skapa_arbetskatalogen(rot, forutsattningar)
    utdata, loggen = rot / "utdata", rot / "logg"
    utdata.touch()
    loggen.touch()
    miljo = {
        "PATH": f"{_skapa_uv(rot)}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_OUTPUT": str(utdata),
        "PLANEN": forutsattningar.planen(),
        "LOGGEN": str(loggen),
        "SANITY_PROJEKT_ID": forutsattningar.projekt_id,
    }
    svar = subprocess.run(
        ["bash", f"scripts/{SKRIPTET.name}", RESERVEN],
        cwd=arbetskatalog,
        env=miljo,
        timeout=GRANS_SEKUNDER,
        check=False,
    )
    anropen = [json.loads(rad) for rad in loggen.read_text(encoding="utf-8").splitlines()]
    return Utfall(svar.returncode, utdata.read_text(encoding="utf-8"), arbetskatalog, anropen)


SANITY_FUNGERAR_INTE = {
    "innehallsfel": Forutsattningar(innehallsfel=(("sanity", SANITYS_FEL),)),
    "sanity_svarar_inte": Forutsattningar(byggfel=("sanity",)),
    "sajttesterna": Forutsattningar(sajtfel=("sanity",)),
    "lighthouse": Forutsattningar(lighthousefel=True),
}
INGET_FUNGERAR = {
    "reserven_saknas": Forutsattningar(byggfel=("sanity",), reserven_finns=False),
    "lighthouse_och_reserven_saknas": Forutsattningar(lighthousefel=True, reserven_finns=False),
    "reserven_har_innehallsfel": Forutsattningar(
        innehallsfel=(("sanity", SANITYS_FEL), ("reserv", RESERVENS_FEL))
    ),
    "reserven_gar_inte_att_bygga": Forutsattningar(byggfel=("sanity", "reserv")),
    "reserven_klarar_inte_sajttesterna": Forutsattningar(byggfel=("sanity",), sajtfel=("reserv",)),
}


def test_fungerar_sanity_anvands_inte_reserven(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path, Forutsattningar())

    assert (utfallet.status, utfallet.utdata.split()) == (0, ["kallan=sanity"])
    assert utfallet.dist() == "sanity"
    assert utfallet.byggda_kallor() == ["sanity"]


@pytest.mark.parametrize(
    "forutsattningar", SANITY_FUNGERAR_INTE.values(), ids=SANITY_FUNGERAR_INTE.keys()
)
def test_fungerar_inte_sanity_byggs_reserven(
    forutsattningar: Forutsattningar, tmp_path: Path
) -> None:
    utfallet = _kor(tmp_path, forutsattningar)

    assert (utfallet.status, utfallet.utdata.split()) == (0, ["kallan=reserv"])
    assert utfallet.dist() == "reserv"
    assert utfallet.byggda_kallor() == ["sanity", "reserv"]


@pytest.mark.parametrize("forutsattningar", INGET_FUNGERAR.values(), ids=INGET_FUNGERAR.keys())
def test_fungerar_ingen_kalla_lyckas_skriptet_anda(
    forutsattningar: Forutsattningar, tmp_path: Path
) -> None:
    utfallet = _kor(tmp_path, forutsattningar)

    assert (utfallet.status, utfallet.utdata.split()) == (0, ["kallan=ingen"])


def test_innehallsfelet_i_det_senaste_innehallet_ar_kvar_nar_reserven_lyckas(
    tmp_path: Path,
) -> None:
    """Felmejlet skickar det till redigeraren (punkt 3)."""
    utfallet = _kor(tmp_path, SANITY_FUNGERAR_INTE["innehallsfel"])

    assert utfallet.innehallsfelet() == SANITYS_FEL


def test_felet_i_det_senaste_innehallet_skrivs_inte_over_av_reservens(tmp_path: Path) -> None:
    """Redigeraren kan rätta det senaste innehållet, men inte reserven."""
    utfallet = _kor(tmp_path, INGET_FUNGERAR["reserven_har_innehallsfel"])

    assert utfallet.innehallsfelet() == SANITYS_FEL


def test_ett_innehallsfel_som_bara_finns_i_reserven_lamnas_inte(tmp_path: Path) -> None:
    forutsattningar = Forutsattningar(
        byggfel=("sanity",), innehallsfel=(("reserv", RESERVENS_FEL),)
    )

    utfallet = _kor(tmp_path, forutsattningar)

    assert utfallet.utdata.split() == ["kallan=ingen"]
    assert utfallet.innehallsfelet() is None


@pytest.mark.parametrize(
    ("byggfel", "kallan"), [((), "sanity"), (("sanity",), "reserv")], ids=["lyckas", "fallerar"]
)
def test_ett_innehallsfel_fran_ett_tidigare_bygge_ar_borta(
    byggfel: tuple[str, ...], kallan: str, tmp_path: Path
) -> None:
    """Bygget från Sanity lyckas, eller fallerar utan innehållsfel."""
    utfallet = _kor(tmp_path, Forutsattningar(byggfel=byggfel, gammalt_fel=True))

    assert utfallet.utdata.split() == [f"kallan={kallan}"]
    assert utfallet.innehallsfelet() is None


def test_utan_projekt_byggs_ogonblicksbilden(tmp_path: Path) -> None:
    """Så länge repo-variabeln saknas (punkt 1), också när det finns en reserv."""
    utfallet = _kor(tmp_path, Forutsattningar(projekt_id=""))

    assert (utfallet.status, utfallet.utdata.split()) == (0, ["kallan=ogonblicksbild"])
    assert utfallet.byggda_kallor() == ["ogonblicksbild"]


def test_ett_fel_i_bygget_fran_ogonblicksbilden_stoppar_som_forut(tmp_path: Path) -> None:
    """Felet ligger då i koden, inte i innehållet."""
    utfallet = _kor(tmp_path, Forutsattningar(projekt_id="", byggfel=("ogonblicksbild",)))

    assert utfallet.byggda_kallor() == ["ogonblicksbild"]
    assert utfallet.status != 0


# --- Lighthouse (punkt 2) ---


def test_lighthouse_kors_pa_det_senaste_innehallet_efter_sajttesterna(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path, Forutsattningar())
    sajttesterna = [nr for nr, anrop in enumerate(utfallet.anropen) if "tests/sajt" in anrop]

    assert utfallet.anropen[-1] == ["lighthouse.sh", "sanity"]
    assert len(sajttesterna) == 1


def test_reserven_provas_inte_med_lighthouse(tmp_path: Path) -> None:
    """Prestanda stoppar aldrig en brådskande rättelse."""
    utfallet = _kor(tmp_path, SANITY_FUNGERAR_INTE["lighthouse"])

    assert utfallet.utdata.split() == ["kallan=reserv"]
    assert utfallet.matta_med_lighthouse() == ["sanity"]


def test_ogonblicksbilden_provas_inte_med_lighthouse(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path, Forutsattningar(projekt_id="", lighthousefel=True))

    assert utfallet.utdata.split() == ["kallan=ogonblicksbild"]
    assert utfallet.matta_med_lighthouse() == []


# --- Bildcachen (punkt 4) ---

OLIKA_BILDER = Forutsattningar(
    bilder=(("sanity", (GEMENSAM, NY)), ("reserv", (GEMENSAM, GAMMAL))),
    cachen=(GEMENSAM, GAMMAL),
)
"""Det senaste innehållet har bytt ut en bild som reserven använder."""


@pytest.mark.parametrize(
    "felet", [{"sajtfel": ("sanity",)}, {"lighthousefel": True}], ids=["sajttesterna", "lighthouse"]
)
def test_reserven_far_bilden_som_forsoket_med_sanity_rensade(
    felet: dict[str, Any], tmp_path: Path
) -> None:
    utfallet = _kor(tmp_path, replace(OLIKA_BILDER, **felet))

    assert utfallet.utdata.split() == ["kallan=reserv"]
    assert utfallet.cachen() == [_bildfil(GAMMAL), _bildfil(GEMENSAM)]


def test_efter_ett_lyckat_bygge_fran_sanity_har_cachen_bara_dess_bilder(tmp_path: Path) -> None:
    utfallet = _kor(tmp_path, OLIKA_BILDER)

    assert utfallet.utdata.split() == ["kallan=sanity"]
    assert utfallet.cachen() == [_bildfil(GEMENSAM), _bildfil(NY)]


def test_cachen_aterstalls_utan_att_kopian_hamnar_i_den(tmp_path: Path) -> None:
    """Reserven fallerar före rensningen, så cachen är som den lades tillbaka."""
    utfallet = _kor(tmp_path, replace(OLIKA_BILDER, sajtfel=("sanity",), byggfel=("reserv",)))

    assert utfallet.utdata.split() == ["kallan=ingen"]
    assert utfallet.cachen() == [_bildfil(GAMMAL), _bildfil(GEMENSAM)]


@pytest.mark.parametrize(
    ("sajtfel", "kallan"), [((), "sanity"), (("sanity",), "reserv")], ids=["sanity", "reserv"]
)
def test_en_saknad_bildcache_faller_inte_skriptet(
    sajtfel: tuple[str, ...], kallan: str, tmp_path: Path
) -> None:
    """Som vid den första körningen. Bilderna finns då i Sanity."""
    bilder = (("sanity", (GEMENSAM, NY)), ("reserv", (GEMENSAM,)))

    utfallet = _kor(tmp_path, Forutsattningar(bilder=bilder, sajtfel=sajtfel))

    assert (utfallet.status, utfallet.utdata.split()) == (0, [f"kallan={kallan}"])
