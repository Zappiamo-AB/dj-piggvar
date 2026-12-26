"""Integrationstester mot testprojektet i Sanity (T158, research R31).

Fixturen laddar upp testinnehållet med `scripts/ladda_testinnehall.py` (T375), skapar två
testdokument med prefixet `test-<körning>-` och bygger sajten med `--innehall sanity`, som
`make build INNEHALL=sanity`:

- en ny DJ som publiceras och sedan får en ändring som bara sparas som utkast (US4-2, US4-4),
- en DJ som bara finns som utkast (US4-2).

Testdokumenten tas bort efteråt. `_updatedAt` sätts av Sanity, så testerna antar inget datum.
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from klient import Klient, klient_ur_miljon, korningens_prefix, vanta_tills

from djpiggvar.innehall import SanityKalla

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import ladda_testinnehall  # noqa: E402

pytestmark = [pytest.mark.sanity, pytest.mark.timeout(600)]

DATA = ROT / "tests" / "data" / "innehall"
BAS_URL = "https://djpiggvar.zappiamo.se"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
FASTA_SIDOR = {
    "start",
    "om-oss",
    "utrustning",
    "vanliga-fragor",
    "pris-och-boka",
    "kontakt",
    "integritet",
}


@dataclass(frozen=True)
class DjITestet:
    """En DJ som testet skapar. `id_` är det publicerade id:t."""

    id_: str
    namn: str
    slug: str
    kort_presentation: str

    def dokument(self) -> dict[str, Any]:
        """Stigs dokument i testinnehållet med testets id, namn, slug och text, utan foto."""
        stig = next(d for d in ladda_testinnehall.sanity_dokument(DATA) if d["_id"] == "dj-stig")
        dokument = {key: varde for key, varde in stig.items() if key != "foto"}
        return {
            **dokument,
            "_id": self.id_,
            "namn": self.namn,
            "slug": {"_type": "slug", "current": self.slug},
            "kort_presentation": {"sv": self.kort_presentation},
            "ordning": 99,
        }


@dataclass(frozen=True)
class Bygget:
    dist: Path
    publicerad: DjITestet
    utkastets_text: str
    bara_utkast: DjITestet


def _dj_i_testet(prefix: str, namn: str) -> DjITestet:
    return DjITestet(
        id_=f"{prefix}dj-{namn}",
        namn=f"Test-DJ {namn} {prefix}",
        slug=f"{prefix}{namn}",
        kort_presentation=f"Publicerad presentation av test-DJ:n {namn} i körningen {prefix}.",
    )


@pytest.fixture(scope="module")
def klient() -> Klient:
    return klient_ur_miljon()


@pytest.fixture(scope="module")
def testinnehallet() -> None:
    """Testinnehållet i testprojektet. Skriptet går att köra flera gånger (T375)."""
    assert ladda_testinnehall.main([]) == 0


def _syns_i_cdn(klient: Klient, id_: str) -> bool:
    return bool(klient.fraga(f'*[_id == "{id_}"]{{_id}}', cdn=True))


def _bygg_med_sanity(utkatalog: Path) -> Path:
    miljo = {**os.environ, "DJPIGGVAR_FORETAG": str(ROT / "tests" / "data" / "foretag.toml")}
    kommando = [sys.executable, "-m", "djpiggvar.ingangar.bygg", "--innehall", "sanity"]
    subprocess.run([*kommando, "--ut", str(utkatalog)], cwd=ROT, env=miljo, check=True)
    return utkatalog


def _skapa_testdokumenten(klient: Klient, prefix: str) -> tuple[DjITestet, DjITestet, str]:
    publicerad, bara_utkast = _dj_i_testet(prefix, "ny"), _dj_i_testet(prefix, "utkast")
    utkastets_text = f"Ändring som bara finns i utkastet i körningen {prefix}."
    klient.skapa_utkast(publicerad.dokument())
    klient.publicera(publicerad.id_)
    klient.andra_utkast(publicerad.id_, {"kort_presentation": {"sv": utkastets_text}})
    klient.skapa_utkast(bara_utkast.dokument())
    return publicerad, bara_utkast, utkastets_text


@pytest.fixture(scope="module")
def bygget(
    klient: Klient, testinnehallet: None, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[Bygget]:
    prefix = korningens_prefix()
    publicerad, bara_utkast, utkastets_text = _skapa_testdokumenten(klient, prefix)
    try:
        vanta_tills(lambda: _syns_i_cdn(klient, publicerad.id_))
        dist = _bygg_med_sanity(tmp_path_factory.mktemp("dist"))
        yield Bygget(dist, publicerad, utkastets_text, bara_utkast)
    finally:
        klient.ta_bort(publicerad.id_)
        klient.ta_bort(bara_utkast.id_)


def _las(dist: Path, *delar: str) -> str:
    return dist.joinpath(*delar).read_text(encoding="utf-8")


def _personerna_pa_om_oss(dist: Path) -> list[str]:
    """Namnen på `Person` i Om oss JSON-LD."""
    objekten = []
    for block in map(json.loads, JSON_LD.findall(_las(dist, "om-oss", "index.html"))):
        objekten.extend(block.get("@graph", [block]))
    sidor = [o for o in objekten if o.get("@type") == "AboutPage"]
    return [p["name"] for sida in sidor for p in sida.get("mainEntity", [])]


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_ny_dj_publiceras(bygget: Bygget) -> None:
    dj, dist = bygget.publicerad, bygget.dist
    adress = f"{BAS_URL}/dj/{dj.slug}/"

    assert dj.kort_presentation in _las(dist, "dj", dj.slug, "index.html")
    assert dj.namn in _las(dist, "om-oss", "index.html")
    assert adress in _las(dist, "sitemap.xml")
    assert f"]({adress})" in _las(dist, "llms.txt")
    assert dj.namn in _personerna_pa_om_oss(dist)


@pytest.mark.scenario("001", "us4_s2")
def test_us4_s2_utkast_syns_inte(bygget: Bygget) -> None:
    dist, dj, utkast = bygget.dist, bygget.publicerad, bygget.bara_utkast

    assert bygget.utkastets_text not in _las(dist, "dj", dj.slug, "index.html")
    assert bygget.utkastets_text not in _las(dist, "om-oss", "index.html")
    assert not (dist / "dj" / utkast.slug).exists()
    assert utkast.namn not in _las(dist, "om-oss", "index.html")
    assert utkast.slug not in _las(dist, "sitemap.xml")


@pytest.mark.usefixtures("testinnehallet")
def test_sanity_kallan_mappar_riktiga_svar_fran_testprojektet() -> None:
    """Kompletterar de uppspelade svaren i `tests/innehall/test_sanity_kalla.py` (T101)."""
    kalla = SanityKalla(projekt_id=os.environ["SANITY_PROJEKT_ID"])

    assert set(kalla.sidor()) >= FASTA_SIDOR
    assert "stig" in [dj.slug for dj in kalla.djar()]
    assert isinstance(kalla.tillvalstexter()["toppar"].uppdaterad, date)
    assert kalla.bokningsvillkor().text.sv
