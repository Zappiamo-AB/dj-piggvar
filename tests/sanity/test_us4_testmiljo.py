"""Publiceringen hela vägen, mot testprojektet i Sanity och testmiljön (T159, research R31).

Testet publicerar via Sanitys Actions API i testprojektet `djpiggvar-test`. Webhooken där
startar `publicera.yml` med `miljo=test` (T154), som bygger från testprojektet och driftsätter
till testmiljön `test.djpiggvar.zappiamo.se`. Testet startar alltså ingen körning själv
(ägarens beslut 2026-12-27):

- US4-1: en ändrad text på en DJ-sida syns i testmiljön inom 10 minuter, och tiden skrivs ut.
- US4-5: en DJ utan presentation (ett obligatoriskt fält) publiceras via API:t. Körningen av
  `publicera.yml` fallerar, steget som skickar felmejlet till SES-simulatorn går igenom, och
  testsajten är oförändrad. Körningen läses via GitHub Actions API (`korningar.py`).
- US4-7: en avpublicerad DJ-sida ger 301 till `/om-oss/`.

Testerna kan bli gröna först efter merge, eftersom OIDC-rollen bara litar på `main` och
`publicera.yml` måste finnas på `main`. De kräver, utöver `SANITY_PROJEKT_ID` och
`SANITY_TEST_TOKEN`, `GITHUB_TOKEN` och `GITHUB_REPOSITORY`, och hoppar annars över sig själva.
"""

import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message
from pathlib import Path
from typing import Any

import pytest
import yaml
from klient import Klient, klient_ur_miljon, korningens_prefix
from korningar import (
    Actions,
    Korning,
    Publicering,
    actions_ur_miljon,
    saknade_github_variabler,
)

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))
sys.path.insert(0, str(ROT / "tests" / "unit"))

import uttryck  # noqa: E402

import ladda_testinnehall  # noqa: E402

pytestmark = [
    pytest.mark.sanity,
    pytest.mark.timeout(1800),
    pytest.mark.skipif(
        bool(saknade_github_variabler()),
        reason=f"Testerna mot testmiljön kräver {', '.join(saknade_github_variabler())}",
    ),
]

DATA = ROT / "tests" / "data" / "innehall"
PUBLICERA = ROT / ".github" / "workflows" / "publicera.yml"
TESTMILJON = "https://test.djpiggvar.zappiamo.se"
TIO_MINUTER = 10 * 60
"""Publicerade ändringar ska synas inom 10 minuter (US4-1, FR-028)."""
INTERVALL = 15
OM_OSS = "/om-oss/"
FELMEJLET = "scripts/publiceringsfel.py"
BYGGET_MED_SANITY = "--innehall sanity"


@dataclass(frozen=True)
class Svar:
    status: int
    plats: str | None
    text: str


class _FoljerInteOmdirigeringar(urllib.request.HTTPRedirectHandler):
    """Ger svaret med 301 som det är, i stället för att följa det."""

    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None


def _svaret(status: int, huvuden: Message, kropp: bytes) -> Svar:
    return Svar(status, huvuden.get("Location"), kropp.decode("utf-8", errors="replace"))


def _hamta(sokvag: str) -> Svar:
    """Sidan i testmiljön. En omdirigering följs inte."""
    oppnare = urllib.request.build_opener(_FoljerInteOmdirigeringar)
    try:
        with oppnare.open(f"{TESTMILJON}{sokvag}", timeout=20) as svar:
            return _svaret(svar.status, svar.headers, svar.read())
    except urllib.error.HTTPError as fel:  # ett svar med felkod är också ett svar
        return _svaret(fel.code, fel.headers, fel.read())


def _djsidan(slug: str) -> str:
    return f"/dj/{slug}/"


def _syns(slug: str, text: str) -> bool:
    svar = _hamta(_djsidan(slug))
    return svar.status == 200 and text in svar.text


def _utan(dokument: dict[str, Any], falt: str) -> dict[str, Any]:
    return {nyckel: varde for nyckel, varde in dokument.items() if nyckel != falt}


@dataclass(frozen=True)
class DjITestmiljon:
    """En DJ som testet publicerar. `id_` är det publicerade id:t."""

    id_: str
    namn: str
    slug: str
    kort_presentation: str

    def dokument(self) -> dict[str, Any]:
        """Stigs dokument i testinnehållet med testets id, namn, slug och text, utan foto."""
        stig = next(d for d in ladda_testinnehall.sanity_dokument(DATA) if d["_id"] == "dj-stig")
        return {
            **_utan(stig, "foto"),
            "_id": self.id_,
            "namn": self.namn,
            "slug": {"_type": "slug", "current": self.slug},
            "kort_presentation": {"sv": self.kort_presentation},
            "ordning": 98,
        }

    def utan_presentation(self) -> dict[str, Any]:
        """Dokumentet utan presentation, ett obligatoriskt fält (US4-5)."""
        return _utan(self.dokument(), "presentation")


def _dj_i_testmiljon(prefix: str, namn: str) -> DjITestmiljon:
    return DjITestmiljon(
        id_=f"{prefix}dj-{namn}",
        namn=f"Test-DJ {namn} {prefix}",
        slug=f"{prefix}{namn}",
        kort_presentation=f"Presentation av test-DJ:n {namn} i körningen {prefix}.",
    )


def _skapa_och_publicera(klient: Klient, dokument: dict[str, Any]) -> None:
    klient.skapa_utkast(dokument)
    klient.publicera(str(dokument["_id"]))


def _publicera_yml() -> dict[Any, Any]:
    flodet: dict[Any, Any] = yaml.safe_load(PUBLICERA.read_text(encoding="utf-8"))
    return flodet


def _testmiljons_titel() -> str:
    """Körningens namn (`run-name`) när webhooken startar publicera.yml med `miljo=test`."""
    return uttryck.fyll_i(_publicera_yml()["run-name"], {"inputs": {"miljo": "test"}})


def _publicering_fran_nu(actions: Actions) -> Publicering:
    """Publiceringen av ändringen som testet strax gör. Fallerar den stannar väntan (T402)."""
    return Publicering(actions, datetime.now(UTC), _testmiljons_titel())


@pytest.fixture(scope="module")
def klient() -> Klient:
    return klient_ur_miljon()


@pytest.fixture(scope="module")
def actions() -> Actions:
    return actions_ur_miljon()


@pytest.fixture(scope="module")
def testinnehallet() -> None:
    """Testinnehållet i testprojektet, som bygget behöver. Skriptet går att köra flera gånger
    (T375)."""
    assert ladda_testinnehall.main([]) == 0


@pytest.fixture(scope="module")
def publicerad_dj(
    klient: Klient, actions: Actions, testinnehallet: None
) -> Iterator[DjITestmiljon]:
    """En DJ som är publicerad och syns i testmiljön. Tas bort efteråt."""
    dj = _dj_i_testmiljon(korningens_prefix(), "publicerad")
    publicering = _publicering_fran_nu(actions)
    _skapa_och_publicera(klient, dj.dokument())
    try:
        publicering.vanta_tills(
            lambda: _syns(dj.slug, dj.kort_presentation), TIO_MINUTER, INTERVALL
        )
        yield dj
    finally:
        klient.ta_bort(dj.id_)


@dataclass(frozen=True)
class OgiltigPublicering:
    """En DJ utan presentation, när den publicerades och sitemapen i testmiljön före."""

    dj: DjITestmiljon
    sedan: datetime
    sitemap_fore: str


@pytest.fixture
def ogiltig_publicering(klient: Klient, testinnehallet: None) -> Iterator[OgiltigPublicering]:
    """Publicerar en DJ utan presentation och tar bort den efteråt, så att nästa publicering
    går igenom."""
    dj = _dj_i_testmiljon(korningens_prefix(), "ogiltig")
    sitemap_fore = _hamta("/sitemap.xml").text
    sedan = datetime.now(UTC)
    _skapa_och_publicera(klient, dj.utan_presentation())
    try:
        yield OgiltigPublicering(dj, sedan, sitemap_fore)
    finally:
        klient.ta_bort(dj.id_)


def _stegets_namn(kommando: str) -> str:
    """Namnet på steget i publicera.yml vars kommando innehåller texten. Steget hittas via sitt
    kommando, och namnet används bara för att jämföra med stegen i Actions API:ts svar."""
    jobben = _publicera_yml()["jobs"].values()
    stegen = [steg for jobb in jobben for steg in jobb.get("steps", [])]
    (steg,) = [steg for steg in stegen if kommando in str(steg.get("run"))]
    return str(steg["name"])


def _stegets_slutsats(actions: Actions, korning: Korning, namn: str) -> str | None:
    (steg,) = [steg for steg in actions.stegen(korning) if steg.namn == namn]
    return steg.slutsats


@pytest.mark.scenario("001", "us4_s1")
def test_us4_s1_publicering_syns_inom_10_minuter(
    klient: Klient, actions: Actions, publicerad_dj: DjITestmiljon
) -> None:
    dj = publicerad_dj
    ny_text = f"Ändrad presentation av {dj.namn}, publicerad {datetime.now(UTC).isoformat()}."
    publicering = _publicering_fran_nu(actions)
    start = time.monotonic()
    klient.andra_utkast(dj.id_, {"kort_presentation": {"sv": ny_text}})
    klient.publicera(dj.id_)

    publicering.vanta_tills(lambda: _syns(dj.slug, ny_text), TIO_MINUTER, INTERVALL)

    sekunder = time.monotonic() - start
    print(f"Ändringen syntes i testmiljön efter {sekunder:.0f} sekunder.")
    assert sekunder <= TIO_MINUTER


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_innehallsfel_stoppar_publiceringen(
    actions: Actions, ogiltig_publicering: OgiltigPublicering
) -> None:
    korning = actions.vanta_pa_avslutad_korning(
        ogiltig_publicering.sedan, _testmiljons_titel(), TIO_MINUTER
    )

    assert korning.slutsats == "failure", korning.adress
    assert _stegets_slutsats(actions, korning, _stegets_namn(BYGGET_MED_SANITY)) == "failure"
    assert _stegets_slutsats(actions, korning, _stegets_namn(FELMEJLET)) == "success"
    assert _hamta(_djsidan(ogiltig_publicering.dj.slug)).status != 200
    assert _hamta("/sitemap.xml").text == ogiltig_publicering.sitemap_fore


def _forsta_omdirigeringen(publicering: Publicering, sidan: str) -> Svar:
    """Det första svaret med 301. Väntan gäller publiceringen, som ersätter sidan med en markering
    efter synken (research R63). Sidan hämtas inte igen, eftersom nästa svar kan komma från en av
    CloudFronts noder som har den förra sidan kvar i cachen (T434)."""
    svaren: list[Svar] = []

    def omdirigeras() -> bool:
        svaren.append(_hamta(sidan))
        return svaren[-1].status == 301

    publicering.vanta_tills(omdirigeras, TIO_MINUTER, INTERVALL)
    return svaren[-1]


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_avpublicerad_dj_omdirigeras(
    klient: Klient, actions: Actions, publicerad_dj: DjITestmiljon
) -> None:
    sidan = _djsidan(publicerad_dj.slug)
    publicering = _publicering_fran_nu(actions)
    klient.avpublicera(publicerad_dj.id_)

    assert _forsta_omdirigeringen(publicering, sidan).plats == OM_OSS
