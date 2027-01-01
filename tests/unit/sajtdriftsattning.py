"""Kör repots action `driftsatt-sajt` med en låtsad bucket (T445, research R63).

Actionens steg, skripten i `scripts/` och `djpiggvar.ingangar.omdirigeringar` är de riktiga. Bara
`aws` är låtsad (`latsad_s3.py`), och `uv run python` blir testets egen Python. Testet säger vad
bucketen har före driftsättningen och vilka filer `dist/` har, och läser efteråt bucketen.
"""

import json
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
from arbetsflodeskorning import Jobbkorning, Verkstad, skapa_verkstad  # noqa: E402
from latsad_s3 import Bucket  # noqa: E402

from djpiggvar.ingangar.sokvagar import BAS_URL  # noqa: E402

ACTIONEN = "./.github/actions/driftsatt-sajt"
STACKEN = "DjPiggvarTestSite"
CDK_UTDATA = "build/cdk-test.json"
FOREGAENDE = "build/driftsatt-sitemap-test.xml"
STACKENS_UTDATA = {
    "SajtBucketNamn": "exempel-sajt",
    "DistributionId": "EEXEMPEL",
    "DistributionDoman": "exempel.cloudfront.net",
}
LATSAD_AWS = """import sys
from pathlib import Path
sys.path.insert(0, {katalog!r})
import latsad_s3
sys.exit(latsad_s3.kor(Path({bucket!r}), sys.argv[1:]))
"""
LATSAD_UV = """import os, sys
argument = sys.argv[sys.argv.index("python") + 1:]
os.execv(sys.executable, [sys.executable, *argument])
"""


def sitemap(sokvagar: Iterable[str]) -> str:
    """En sitemap med adresserna, som den bygget skriver (contracts/sajt.md)."""
    adresser = "".join(f"<url><loc>{BAS_URL}{sokvag}</loc></url>" for sokvag in sokvagar)
    return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{adresser}</urlset>'


def sidans_fil(sokvag: str) -> str:
    """Nyckeln i bucketen för en sidas sökväg: `/dj/stig/` ger `dj/stig/index.html`."""
    return f"{sokvag.removeprefix('/')}index.html"


def sidans_innehall(sokvag: str) -> str:
    return f"<html>Sidan {sokvag}</html>"


@dataclass(frozen=True)
class Driftsattning:
    """En driftsättning av sajten i en egen arbetskatalog."""

    verkstad: Verkstad
    bucket: Bucket

    def _skriv(self, fil: str, text: str) -> None:
        sokvag = self.verkstad.arbetskatalog / fil
        sokvag.parent.mkdir(parents=True, exist_ok=True)
        sokvag.write_text(text, encoding="utf-8")

    def lagg_i_dist(self, fil: str, text: str) -> None:
        self._skriv(f"dist/{fil}", text)

    def bygg(self, *sokvagar: str) -> None:
        """Skriver sidorna och deras sitemap i `dist/`."""
        for sokvag in sokvagar:
            self.lagg_i_dist(sidans_fil(sokvag), sidans_innehall(sokvag))
        self.lagg_i_dist("sitemap.xml", sitemap(sokvagar))

    def satt_foregaende(self, *sokvagar: str) -> None:
        """Sitemapen som var driftsatt före synken."""
        self._skriv(FOREGAENDE, sitemap(sokvagar))

    def kor(self) -> bool:
        """Kör actionens steg i ordning. Sant om alla lyckas."""
        self._skriv(CDK_UTDATA, json.dumps({STACKEN: STACKENS_UTDATA}))
        indata = {"cdk-utdata": CDK_UTDATA, "stack": STACKEN, "foregaende-sitemap": FOREGAENDE}
        stegen = arbetsfloden.skriv_ut({"uses": ACTIONEN, "with": indata})
        return Jobbkorning({}, {"steps": stegen}, {"github": {}}, self.verkstad).kor()


def skapa(rot: Path) -> Driftsattning:
    """En tom bucket och en arbetskatalog med repots skript."""
    rot.mkdir(parents=True, exist_ok=True)
    verkstad = skapa_verkstad(rot)
    (verkstad.arbetskatalog / "scripts").symlink_to(ROT / "scripts")
    bucketen = rot / "bucket"
    katalog = str(ROT / "tests" / "unit")
    verkstad.lagg_till_kommando("aws", LATSAD_AWS.format(katalog=katalog, bucket=str(bucketen)))
    verkstad.lagg_till_kommando("uv", LATSAD_UV)
    return Driftsattning(verkstad, Bucket(bucketen))
