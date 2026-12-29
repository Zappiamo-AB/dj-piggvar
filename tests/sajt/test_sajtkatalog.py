"""Sajttesterna prövar den redan byggda katalogen i `SAJT_DIST` när variabeln är satt, och
annars en egen katalog från ögonblicksbilden (FR-029, T114, `sajtkatalog.py`). Företagsuppgifterna
läses ur samma fil som bygget använde (ägarens beslut 2026-12-27), och innehållet ur det innehåll
som bygget använde (T383 (a), ägarens beslut 2026-12-28). Stycken jämförs som text, eftersom
bygget från Sanity sparar rik text som HTML (T390). DJ-kortet för en DJ tas fram med
alternativtexten för DJ:ns foto, eftersom Om oss kan ha fler DJ:er (T391)."""

import json
from pathlib import Path

import pytest
from sajtkatalog import (
    BYGGETS_FORETAG,
    FORETAG_VARIABEL,
    INNEHALL_VARIABEL,
    MILJOVARIABEL,
    TESTDATANS_FORETAG,
    TESTDATANS_INNEHALL,
    byggd_katalog,
    djarnas_adresser,
    djkortet_med_fotot,
    djkortet_till,
    foretagets_fil,
    innehallets_katalog,
    las_innehallet,
    som_text,
    stycken_som_text,
)


@pytest.mark.parametrize("miljo", [{}, {MILJOVARIABEL: ""}], ids=["saknas", "tom"])
def test_utan_sajt_dist_byggs_en_egen_katalog(miljo: dict[str, str]) -> None:
    assert byggd_katalog(miljo) is None


def test_sajt_dist_pekar_ut_den_byggda_katalogen(tmp_path: Path) -> None:
    assert byggd_katalog({MILJOVARIABEL: str(tmp_path)}) == tmp_path.resolve()


def test_en_relativ_sajt_dist_raknas_fran_arbetskatalogen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "dist").mkdir()
    monkeypatch.chdir(tmp_path)

    assert byggd_katalog({MILJOVARIABEL: "dist"}) == (tmp_path / "dist").resolve()


def test_en_sajt_dist_som_inte_finns_ger_fel(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        byggd_katalog({MILJOVARIABEL: str(tmp_path / "saknas")})


@pytest.mark.parametrize(
    ("miljo", "fil"),
    [
        ({}, TESTDATANS_FORETAG),
        ({MILJOVARIABEL: "dist"}, BYGGETS_FORETAG),
        ({MILJOVARIABEL: "dist", FORETAG_VARIABEL: str(TESTDATANS_FORETAG)}, TESTDATANS_FORETAG),
        ({FORETAG_VARIABEL: str(BYGGETS_FORETAG)}, BYGGETS_FORETAG),
    ],
    ids=["egen_katalog", "sajt_dist", "sajt_dist_med_vald_fil", "egen_katalog_med_vald_fil"],
)
def test_foretagsuppgifterna_lases_ur_samma_fil_som_bygget(
    miljo: dict[str, str], fil: Path
) -> None:
    assert foretagets_fil(miljo) == fil


@pytest.mark.parametrize("miljo", [{}, {MILJOVARIABEL: ""}], ids=["saknas", "tom"])
def test_utan_sajt_dist_jamfors_med_ogonblicksbilden(miljo: dict[str, str], tmp_path: Path) -> None:
    assert innehallets_katalog(miljo, byggets=tmp_path) == TESTDATANS_INNEHALL


def test_med_sajt_dist_jamfors_med_innehallet_som_bygget_sparade(tmp_path: Path) -> None:
    assert innehallets_katalog({MILJOVARIABEL: "dist"}, byggets=tmp_path) == tmp_path


def test_med_sajt_dist_utan_byggets_innehall_blir_det_fel(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        innehallets_katalog({MILJOVARIABEL: "dist"}, byggets=tmp_path / "saknas")


def test_text_jamfors_utan_taggar_med_entiteterna_avkodade() -> None:
    markup = "<p>Konsert &amp; <strong>Kongress</strong>,\n\u00a0Linköping</p>"

    assert som_text(markup) == "Konsert & Kongress , Linköping"


def test_en_avkodad_vinkelparentes_ar_text_och_ingen_tagg() -> None:
    assert som_text("<p>1 &lt;b&gt; 2</p>") == "1 <b> 2"


@pytest.mark.parametrize(
    ("markup", "stycken"),
    [
        ("Ett stycke utan taggar.", ["Ett stycke utan taggar."]),
        (
            "<p>Konsert &amp; Kongress.</p><p>Mest stolt.</p>",
            ["Konsert & Kongress.", "Mest stolt."],
        ),
        ('<p class="ingress">Ett.</p>\n<p>Två.</p>', ["Ett.", "Två."]),
        ("<p></p><p> </p>", []),
    ],
    ids=["oformaterad_text", "rik_text", "stycken_med_attribut", "tomma_stycken"],
)
def test_varje_stycke_i_rik_text_blir_en_text(markup: str, stycken: list[str]) -> None:
    assert stycken_som_text(markup) == stycken


KORTEN = (
    '<article class="dp-card dp-dj"><img alt="Stigs foto"></article>'
    '<article class="dp-card dp-dj"><div class="dp-vinyl"></div></article>'
)


def test_djkortet_med_fotot_ar_kortet_med_alternativtexten() -> None:
    assert djkortet_med_fotot(KORTEN, "Stigs foto") == (
        '<article class="dp-card dp-dj"><img alt="Stigs foto"></article>'
    )


def test_djkortet_med_fotot_saknas_ger_fel() -> None:
    with pytest.raises(AssertionError, match="hittade 0 DJ-kort"):
        djkortet_med_fotot(KORTEN, "Någon annans foto")


def test_sajt_innehall_pekar_ut_innehallet_som_katalogen_byggdes_med(tmp_path: Path) -> None:
    """Går före byggets katalog, så att flera byggen kan prövas samtidigt (T411)."""
    miljo = {MILJOVARIABEL: "dist", INNEHALL_VARIABEL: str(tmp_path)}

    assert innehallets_katalog(miljo, byggets=tmp_path / "byggets") == tmp_path.resolve()


def test_ett_sajt_innehall_som_inte_finns_ger_fel(tmp_path: Path) -> None:
    miljo = {MILJOVARIABEL: "dist", INNEHALL_VARIABEL: str(tmp_path / "saknas")}

    with pytest.raises(FileNotFoundError):
        innehallets_katalog(miljo, byggets=tmp_path)


def test_texterna_lases_utan_blanksteg_runt_och_djarna_far_sina_adresser(tmp_path: Path) -> None:
    """Bygget publicerar texterna utan blanksteg först och sist (T374)."""
    djar = [{"namn": " DJ Anna\n", "slug": "anna", "ordning": 1, "genrer": [" Pop "]}]
    (tmp_path / "dj.json").write_text(json.dumps(djar), encoding="utf-8")
    miljo = {MILJOVARIABEL: "dist", INNEHALL_VARIABEL: str(tmp_path)}

    assert las_innehallet(miljo, "dj") == [
        {"namn": "DJ Anna", "slug": "anna", "ordning": 1, "genrer": ["Pop"]}
    ]
    assert djarnas_adresser(miljo) == ["/dj/anna/"]


def test_djkortet_till_ar_kortet_med_lanken_till_dj_sidan() -> None:
    annas = '<article class="dp-card dp-dj"><a href="/dj/anna/">Anna</a></article>'
    bos = '<article class="dp-card dp-dj"><a href="/dj/bo/">Bo</a></article>'

    assert djkortet_till(annas + bos, "/dj/bo/") == bos
    with pytest.raises(AssertionError):
        djkortet_till(annas, "/dj/bo/")
