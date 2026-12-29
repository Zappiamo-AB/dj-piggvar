"""`scripts/bygg_med_reserv.sh <reservfil>` bygger sajten från den första källan som fungerar
(T409, FR-029, research R61 punkt 1 och 2).

En källa fungerar när bygget och sajttesterna går igenom. Skriptet provar `sanity` och sedan
`reserv`, och skriver källan som `kallan=...` till `$GITHUB_OUTPUT`. Fungerar ingen skriver det
`kallan=ingen` och avslutas ändå med 0, så att servern driftsätts. Utan `SANITY_PROJEKT_ID`
byggs ögonblicksbilden, som förut.

Testerna kör en kopia av skriptet i en egen arbetskatalog med ett låtsat `uv`, som gör det som
`uv run python -m djpiggvar.ingangar.bygg` och `uv run pytest tests/sajt` gör: bygget skriver
`dist/`, svaren från Sanity och innehållsfelet, och sajttesterna prövar det som ligger i `dist/`
när `SAJT_DIST` pekar dit.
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
SKRIPTET = ROT / "scripts" / "bygg_med_reserv.sh"
RESERVEN = "build/reserven.json"
SANITYS_FEL = "Fel i det senaste innehållet"
RESERVENS_FEL = "Fel i reserven"
GAMMALT_FEL = "Fel från ett tidigare bygge"
GRANS_SEKUNDER = 60

LATSAD_UV = """#!{python}
import json, os, sys
from pathlib import Path

argument = sys.argv[1:]
planen = json.loads(os.environ["PLANEN"])
with open(os.environ["LOGGEN"], "a", encoding="utf-8") as logg:
    logg.write(json.dumps(argument) + "\\n")


def bygget():
    kallan = argument[argument.index("--innehall") + 1]
    if kallan == "reserv" and not Path(argument[argument.index("--reserv") + 1]).is_file():
        return 1
    Path("build").mkdir(exist_ok=True)
    if kallan in planen["innehallsfel"]:
        Path("build/innehallsfel.txt").write_text(planen["innehallsfel"][kallan])
        return 1
    if kallan in planen["byggfel"]:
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


@dataclass(frozen=True)
class Forutsattningar:
    """Källorna som inte går att bygga eller inte klarar sajttesterna, och det som finns."""

    innehallsfel: tuple[tuple[str, str], ...] = ()
    byggfel: tuple[str, ...] = ()
    sajtfel: tuple[str, ...] = ()
    reserven_finns: bool = True
    gammalt_fel: bool = False
    projekt_id: str = "abc123xy"

    def planen(self) -> str:
        return json.dumps(
            {
                "innehallsfel": dict(self.innehallsfel),
                "byggfel": self.byggfel,
                "sajtfel": self.sajtfel,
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


def _skapa_arbetskatalogen(rot: Path, forutsattningar: Forutsattningar) -> Path:
    arbetskatalog = rot / "arbete"
    (arbetskatalog / "scripts").mkdir(parents=True)
    (arbetskatalog / "build").mkdir()
    assert SKRIPTET.is_file(), "scripts/bygg_med_reserv.sh saknas"
    shutil.copy(SKRIPTET, arbetskatalog / "scripts" / SKRIPTET.name)
    if forutsattningar.reserven_finns:
        (arbetskatalog / RESERVEN).write_text("{}", encoding="utf-8")
    if forutsattningar.gammalt_fel:
        (arbetskatalog / "build" / "innehallsfel.txt").write_text(GAMMALT_FEL, encoding="utf-8")
    return arbetskatalog


def _skapa_uv(rot: Path) -> Path:
    katalog = rot / "bin"
    katalog.mkdir()
    uv = katalog / "uv"
    uv.write_text(LATSAD_UV.format(python=sys.executable), encoding="utf-8")
    uv.chmod(0o755)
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
}
INGET_FUNGERAR = {
    "reserven_saknas": Forutsattningar(byggfel=("sanity",), reserven_finns=False),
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
