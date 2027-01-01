"""Driftsättningens omdirigeringar för försvunna DJ-sidor (T113, T445, US4-7, research R63,
*Omdirigeringarna*, och R21, ändringen 2026-12-26 punkt 1 och 2).

En försvunnen DJ-sida ersätts i bucketen av en markering: ett objekt på samma plats med metadatat
`omdirigering` satt till `/om-oss/`. Alla omdirigeringar står i `omdirigeringar.json` i bucketen,
ett JSON-objekt från den försvunna sidans sökväg till målet.

Testerna kör actionen `driftsatt-sajt`, som både `deploy.yml` och `publicera.yml` använder, med
de riktiga skripten och en låtsad bucket (`sajtdriftsattning.py`). De prövar vad bucketen har
efteråt och i vilken ordning den ändrades, inte hur stegen är skrivna. Att stegen i `deploy.yml`
ger actionen sin egen sitemap läses ur arbetsflödet.
"""

import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import sajtdriftsattning  # noqa: E402
from latsad_s3 import Objekt  # noqa: E402
from sajtdriftsattning import Driftsattning, sidans_fil, sidans_innehall  # noqa: E402

DEPLOY = arbetsfloden.ARBETSFLODEN / "deploy.yml"
LISTAN = "omdirigeringar.json"
OM_OSS = "/om-oss/"
MARKERINGEN = {"omdirigering": OM_OSS}
STIG = "/dj/stig/"
TURE = "/dj/ture-exempel/"
GAMMAL = "/dj/gammal-dj/"
TURES_FIL = sidans_fil(TURE)
CSS = "css/bundle.css"


@pytest.fixture
def driftsattning(tmp_path: Path) -> Driftsattning:
    """Ture fanns i den förra driftsättningen och finns inte i bygget. Gammal-dj är omdirigerad
    sedan tidigare. Stig finns kvar."""
    ny = sajtdriftsattning.skapa(tmp_path / "jobb")
    ny.bygg("/", OM_OSS, STIG)
    ny.lagg_i_dist(CSS, "body { margin: 0 }")
    ny.satt_foregaende("/", OM_OSS, STIG, TURE)
    for sokvag in ("/", OM_OSS, STIG, TURE):
        ny.bucket.lagg_in(sidans_fil(sokvag), Objekt(f"Den förra sidan {sokvag}"))
    ny.bucket.lagg_in(sidans_fil(GAMMAL), Objekt("", MARKERINGEN))
    ny.bucket.lagg_in(LISTAN, Objekt(json.dumps({GAMMAL: OM_OSS})))
    return ny


def _listan(driftsattning: Driftsattning) -> Any:
    return json.loads(driftsattning.bucket.objekten()[LISTAN].innehall)


def _metadatat(driftsattning: Driftsattning, sokvag: str) -> dict[str, str]:
    """Metadatat på objektet där sidan ligger."""
    objekten = driftsattning.bucket.objekten()
    assert sidans_fil(sokvag) in objekten, f"bucketen har inget objekt för {sokvag}"
    return objekten[sidans_fil(sokvag)].metadata


# --- En försvunnen och en återpublicerad sida ---


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_forsvunnen_dj_sida_ersatts_av_en_markering(
    driftsattning: Driftsattning,
) -> None:
    assert driftsattning.kor()

    assert _metadatat(driftsattning, TURE) == MARKERINGEN
    assert _listan(driftsattning) == {GAMMAL: OM_OSS, TURE: OM_OSS}


def test_markeringen_laddas_upp_med_cache_control_no_cache(driftsattning: Driftsattning) -> None:
    """Annars kan webbläsaren spara 301 också efter att DJ:n har publicerats igen."""
    assert driftsattning.kor()

    markeringen = driftsattning.bucket.objekten()[TURES_FIL]
    assert (markeringen.metadata, markeringen.cache_control) == (MARKERINGEN, "no-cache")


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_den_gamla_sidan_ligger_kvar_tills_markeringen_ersatter_den(
    driftsattning: Driftsattning,
) -> None:
    """Annars ger adressen 404 en kort stund."""
    assert driftsattning.kor()

    handelserna = driftsattning.bucket.handelserna()
    assert f"DELETE {TURES_FIL}" not in handelserna
    assert f"PUT {TURES_FIL}" in handelserna


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_tidigare_omdirigering_ligger_kvar(driftsattning: Driftsattning) -> None:
    """Omdirigeringar läggs bara till (R21 punkt 2), och synken tar inte bort markeringen."""
    assert driftsattning.kor()

    assert _metadatat(driftsattning, GAMMAL) == MARKERINGEN
    assert f"DELETE {sidans_fil(GAMMAL)}" not in driftsattning.bucket.handelserna()


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_omdirigering_i_listan_utan_markering_far_en(
    driftsattning: Driftsattning,
) -> None:
    """Nycklarna från KeyValueStore förs över till listan, men de har ingen markering (T450)."""
    driftsattning.bucket.lagg_in(LISTAN, Objekt(json.dumps({"/dj/fran-storen/": OM_OSS})))

    assert driftsattning.kor()

    assert _metadatat(driftsattning, "/dj/fran-storen/") == MARKERINGEN


def test_en_aterpublicerad_dj_sida_ersatter_markeringen(driftsattning: Driftsattning) -> None:
    driftsattning.bygg("/", OM_OSS, STIG, GAMMAL)

    assert driftsattning.kor()

    sidan = driftsattning.bucket.objekten()[sidans_fil(GAMMAL)]
    assert (sidan.innehall, sidan.metadata) == (sidans_innehall(GAMMAL), {})
    assert _listan(driftsattning) == {TURE: OM_OSS}


def test_en_annan_sida_som_forsvinner_tas_bort(driftsattning: Driftsattning) -> None:
    driftsattning.bucket.lagg_in("klubb/index.html", Objekt("Den förra sidan /klubb/"))
    driftsattning.satt_foregaende("/", OM_OSS, STIG, "/klubb/")

    assert driftsattning.kor()

    assert "klubb/index.html" not in driftsattning.bucket.objekten()


# --- Ordningen ---


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_listan_synken_markeringen_och_sist_invalideringen(
    driftsattning: Driftsattning,
) -> None:
    assert driftsattning.kor()

    handelserna = driftsattning.bucket.handelserna()
    i_ordning = [
        f"PUT {LISTAN}",
        f"PUT {CSS}",
        f"PUT {sidans_fil(STIG)}",
        f"PUT {TURES_FIL}",
        "INVALIDERA /*",
    ]
    assert [handelse for handelse in handelserna if handelse in i_ordning] == i_ordning
    assert handelserna[-1] == "INVALIDERA /*"


@pytest.mark.parametrize("filen", [CSS, "sitemap.xml", "index.html"])
def test_misslyckas_synken_skrivs_ingen_markering(filen: str, driftsattning: Driftsattning) -> None:
    """Den nya listan är redan sparad, så nästa driftsättning skriver markeringen."""
    driftsattning.bucket.neka("PUT", filen)

    assert not driftsattning.kor()

    assert _metadatat(driftsattning, TURE) == {}
    assert _metadatat(driftsattning, GAMMAL) == MARKERINGEN
    assert _listan(driftsattning) == {GAMMAL: OM_OSS, TURE: OM_OSS}


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_en_markering_som_misslyckades_skrivs_av_nasta_driftsattning(
    driftsattning: Driftsattning,
) -> None:
    """Den nya sitemapen är då redan uppladdad, så bara listan visar att sidan försvann."""
    driftsattning.bucket.neka("PUT", TURES_FIL)
    assert not driftsattning.kor()
    assert "PUT sitemap.xml" in driftsattning.bucket.handelserna()
    assert _metadatat(driftsattning, TURE) == {}

    driftsattning.bucket.tillat("PUT", TURES_FIL)
    driftsattning.satt_foregaende("/", OM_OSS, STIG)
    assert driftsattning.kor()

    assert _metadatat(driftsattning, TURE) == MARKERINGEN
    assert f"DELETE {TURES_FIL}" not in driftsattning.bucket.handelserna()


# --- Listan saknas eller går inte att läsa ---


@pytest.mark.scenario("001", "us4_s7")
def test_us4_s7_utan_lista_skapas_den(driftsattning: Driftsattning) -> None:
    """Listan saknas vid den första driftsättningen, och det är inget fel."""
    driftsattning.bucket.ta_bort(LISTAN)

    assert driftsattning.kor()

    assert _metadatat(driftsattning, TURE) == MARKERINGEN
    assert _listan(driftsattning) == {TURE: OM_OSS}


@pytest.mark.parametrize("felet", ["AccessDenied", "SlowDown"])
def test_gar_listan_inte_att_lasa_avbryts_driftsattningen_fore_synken(
    felet: str, driftsattning: Driftsattning
) -> None:
    """Annars tar synken bort markeringarna."""
    driftsattning.bucket.neka("GET", LISTAN, felet)
    fore = driftsattning.bucket.objekten()

    assert not driftsattning.kor()

    assert driftsattning.bucket.handelserna() == []
    assert driftsattning.bucket.objekten() == fore


@pytest.mark.parametrize("innehallet", ["{inte json", json.dumps([GAMMAL])])
def test_en_lista_som_inte_gar_att_tolka_avbryter_driftsattningen_fore_synken(
    innehallet: str, driftsattning: Driftsattning
) -> None:
    driftsattning.bucket.lagg_in(LISTAN, Objekt(innehallet))

    assert not driftsattning.kor()

    assert driftsattning.bucket.handelserna() == []


# --- Stegen i deploy.yml ---


def _platsen(stegen: list[dict[str, Any]], *texter: str) -> int:
    """Platsen för det första steget som innehåller alla texterna."""
    traffar = [nr for nr, steg in enumerate(stegen) if all(text in str(steg) for text in texter)]
    assert traffar, f"inget steg i deploy.yml har {texter!r}"
    return traffar[0]


@pytest.mark.scenario("001", "us4_s7")
@pytest.mark.parametrize(
    ("jobbet", "cdk_utdata", "stack", "sitemapen"),
    [
        (
            "test",
            "build/cdk-test.json",
            "DjPiggvarTestSite",
            "build/driftsatt-sitemap-test.xml",
        ),
        (
            "produktion",
            "build/cdk-produktion.json",
            "DjPiggvarSite",
            "build/driftsatt-sitemap.xml",
        ),
    ],
)
def test_us4_s7_steget_jamfor_med_sin_egen_sitemap_hamtad_fore_synken(
    jobbet: str, cdk_utdata: str, stack: str, sitemapen: str
) -> None:
    stegen = arbetsfloden.jobben(DEPLOY)[jobbet]["steps"]
    driftsattningen = _platsen(stegen, sajtdriftsattning.ACTIONEN)

    assert stegen[driftsattningen]["with"] == {
        "cdk-utdata": cdk_utdata,
        "stack": stack,
        "foregaende-sitemap": sitemapen,
    }
    assert (
        _platsen(stegen, "cdk deploy")
        < _platsen(stegen, "indexnow.py hamta", sitemapen)
        < driftsattningen
    )


def test_teststeget_hamtar_sitemapen_fran_sin_egen_adress() -> None:
    stegen = arbetsfloden.jobben(DEPLOY)["test"]["steps"]
    hamtningen = str(stegen[_platsen(stegen, "indexnow.py hamta")]["run"])

    assert "--bas" in hamtningen
    assert "https://" in hamtningen
    assert "DjPiggvarTestSite.DistributionDoman" in hamtningen
    assert "build/cdk-test.json" in hamtningen
