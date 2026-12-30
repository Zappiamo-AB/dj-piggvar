"""DJ-profilerna i ögonblicksbilden och reglerna för `dj` (T112, FR-034, FR-035).

Fälten och gränserna står i contracts/innehallsmodell.md, avsnittet `dj`. Mixarna hör till US5
och prövas inte här. Ett fel nämner DJ:ns namn och fältets svenska etikett (FR-029).

Social länk (contracts/innehallsmodell.md, *Gemensamt*): `tjanst` är en av åtta tjänster och
`url` är `https` och matchar tjänsten utom för `annan`, annars **fel**. Adressen matchar
tjänsten när värdnamnet är tjänstens domän eller en underdomän till den, till exempel
`instagram.com` och `www.instagram.com` för `instagram` och `open.spotify.com` för `spotify`.
"""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar.sokvagar import BAS_URL
from djpiggvar.innehall import DjProfil, FelIInnehall, SocialLank, las_ogonblicksbild

DATA = Path(__file__).resolve().parents[1] / "data" / "innehall"
STIG = "DJ Stig"


def _stig() -> DjProfil:
    (dj,) = las_ogonblicksbild(DATA).djar()
    return dj


def _dokument(**andring: Any) -> dict[str, Any]:
    """Stigs dokument i ögonblicksbilden med fälten i `andring` ändrade."""
    (dokument,) = json.loads((DATA / "dj.json").read_text(encoding="utf-8"))
    return {**dokument, **andring}


def _skriv_djar(tmp_path: Path, dokument: list[dict[str, Any]]) -> Path:
    (tmp_path / "dj.json").write_text(json.dumps(dokument), encoding="utf-8")
    return tmp_path


def _las_en(tmp_path: Path, **andring: Any) -> DjProfil:
    (dj,) = las_ogonblicksbild(_skriv_djar(tmp_path, [_dokument(**andring)])).djar()
    return dj


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_djns_profil_lases_ur_ogonblicksbilden() -> None:
    dj = _stig()

    assert dj.namn == STIG
    assert dj.slug == "stig"
    assert dj.uppdaterad == date(2026, 12, 26)
    assert dj.kort_presentation.sv.startswith("Göteborgsbaserad DJ")
    assert dj.presentation.sv.startswith("<p>Stig har bakgrund inom både livemusik")


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_eventtyper_och_genrer_lases_i_ordning() -> None:
    dj = _stig()

    assert dj.eventtyper == (
        "brollop",
        "foretagsfest",
        "fodelsedag",
        "student",
        "klubb",
        "privatfest",
    )
    assert dj.genrer == ("Open format", "Klassisk house", "Pop", "Partydängor")


def test_stigs_foto_ar_jogghjulet_med_en_alternativtext_om_motivet() -> None:
    """Ägarens beslut 2026-12-26: fotot är `static/bilder/arkiv/img-1477.jpg`, varianterna
    heter `dj-stig-<bredd>.<format>`. Alternativtexten beskriver motivet (US4-3)."""
    dj = _stig()

    assert dj.foto is not None
    assert dj.foto.fil == "dj-stig"
    assert dj.foto.alt.sv.startswith("En hand på jogghjulet")


def test_stig_har_inget_artal_och_inga_sociala_lankar() -> None:
    """Utan årtal visas inte "DJ sedan"."""
    dj = _stig()

    assert dj.spelar_sedan is None
    assert dj.sociala_lankar == ()


def test_foto_spelar_sedan_och_sociala_lankar_lases(tmp_path: Path) -> None:
    dj = _las_en(
        tmp_path,
        foto={"fil": "stig", "alt": {"sv": "DJ Stig bakom DJ-bordet"}},
        spelar_sedan=2020,
        sociala_lankar=[{"tjanst": "soundcloud", "url": "https://soundcloud.com/exempel"}],
    )

    assert dj.foto is not None
    assert dj.foto.fil == "stig"
    assert dj.spelar_sedan == 2020
    assert [(lank.tjanst, lank.url) for lank in dj.sociala_lankar] == [
        ("soundcloud", "https://soundcloud.com/exempel")
    ]


def test_djarna_sorteras_efter_ordning(tmp_path: Path) -> None:
    """Om oss visar DJ:arna i den ordning redigerarna har valt (contracts/sajt.md)."""
    andra = _dokument(namn="Ture Exempel", slug="ture-exempel", ordning=1)
    forsta = _dokument(ordning=2)
    katalog = _skriv_djar(tmp_path, [forsta, andra])

    assert [dj.slug for dj in las_ogonblicksbild(katalog).djar()] == [
        "ture-exempel",
        "stig",
    ]


def test_utan_djar_ar_listan_tom(tmp_path: Path) -> None:
    assert las_ogonblicksbild(_skriv_djar(tmp_path, [])).djar() == ()


@pytest.mark.parametrize(
    ("andring", "etikett"),
    [
        pytest.param({"kort_presentation": {"sv": "x" * 156}}, "Kort presentation", id="lang"),
        pytest.param({"kort_presentation": {"sv": " "}}, "Kort presentation", id="tom"),
        pytest.param({"presentation": {"sv": " "}}, "Presentation", id="presentation"),
        pytest.param({"slug": "DJ_Stig"}, "Slug", id="slug"),
        pytest.param({"genrer": [f"Genre {n}" for n in range(11)]}, "Genrer", id="elva"),
        pytest.param({"genrer": ["x" * 31]}, "Genrer", id="lang_genre"),
        pytest.param(
            {"foto": {"fil": "stig", "alt": {"sv": " "}}}, "Alternativtext", id="alternativtext"
        ),
    ],
)
def test_fel_i_djns_falt_ger_fel_med_namnet_och_etiketten(
    tmp_path: Path, andring: dict[str, Any], etikett: str
) -> None:
    with pytest.raises(FelIInnehall, match=f"{STIG}.*{etikett}"):
        _las_en(tmp_path, **andring)


def test_kort_presentation_pa_155_tecken_ar_tillaten(tmp_path: Path) -> None:
    """Gränsen är meta-beskrivningens, högst 155 tecken (contracts/innehallsmodell.md, T370).
    156 tecken ger fel, fallet `lang` ovan."""
    dj = _las_en(tmp_path, kort_presentation={"sv": "x" * 155})

    assert len(dj.kort_presentation.sv) == 155


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_ett_namn_pa_48_tecken_stoppar_bygget(tmp_path: Path) -> None:
    """DJ-sidans titel är `<namn> | DJ Piggvar` och får ha högst 60 tecken, så namnet får ha
    högst 47 (contracts/innehallsmodell.md, `dj`, T412)."""
    namn = "x" * 48

    with pytest.raises(FelIInnehall) as felet:
        _las_en(tmp_path, namn=namn)

    assert str(felet.value) == f"DJ:n '{namn}': Namn ska vara 1–47 tecken, är 48."


def test_ett_namn_pa_47_tecken_ar_tillatet(tmp_path: Path) -> None:
    """Blanksteg först och sist räknas inte (T374)."""
    assert _las_en(tmp_path, namn=f" {'x' * 47} ").namn == "x" * 47


def test_ett_tomt_namn_ar_fel(tmp_path: Path) -> None:
    with pytest.raises(FelIInnehall, match="Namn"):
        _las_en(tmp_path, namn="")


def _felet_med_tva_djar(tmp_path: Path, forsta: dict[str, Any], andra: dict[str, Any]) -> str:
    """Felet när källan har två DJ:ar, i den här ordningen."""
    djar = [_dokument(ordning=1, **forsta), _dokument(ordning=2, **andra)]
    with pytest.raises(FelIInnehall) as felet:
        las_ogonblicksbild(_skriv_djar(tmp_path, djar)).djar()
    return str(felet.value)


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize(
    ("forsta", "andra", "namnet_i_felet"),
    [
        pytest.param("DJ Ture", "DJ Ture", "DJ Ture", id="lika"),
        pytest.param("DJ Ture", "dj ture", "dj ture", id="gemener"),
        pytest.param("dj åke", "DJ ÅKE", "DJ ÅKE", id="versalt_a_med_ring"),
        pytest.param("DJ Ture", " DJ Ture ", "DJ Ture", id="blanksteg"),
    ],
)
def test_us4_s5_tva_djar_med_samma_namn_stoppar_bygget(
    tmp_path: Path, forsta: str, andra: str, namnet_i_felet: str
) -> None:
    """`DJ Ture` och `dj ture` är samma namn (ägarens beslut 2026-12-30, T412)."""
    felet = _felet_med_tva_djar(
        tmp_path, {"namn": forsta, "slug": "ture"}, {"namn": andra, "slug": "ture-2"}
    )

    assert felet == f"DJ:n '{namnet_i_felet}': Namnet finns redan hos en annan DJ."


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felet_galler_namnet_nar_bade_namn_och_slug_ar_lika(tmp_path: Path) -> None:
    felet = _felet_med_tva_djar(
        tmp_path, {"namn": "DJ Ture", "slug": "ture"}, {"namn": "dj ture", "slug": "ture"}
    )

    assert felet == "DJ:n 'dj ture': Namnet finns redan hos en annan DJ."


def test_tva_djar_far_inte_ha_samma_slug(tmp_path: Path) -> None:
    katalog = _skriv_djar(tmp_path, [_dokument(), _dokument(namn="Ture Exempel", ordning=2)])

    with pytest.raises(FelIInnehall, match="stig"):
        las_ogonblicksbild(katalog).djar()


@pytest.mark.parametrize("genrer", [[f"Genre {n}" for n in range(10)], ["x" * 30]])
def test_tio_genrer_med_30_tecken_ar_tillatet(tmp_path: Path, genrer: list[str]) -> None:
    assert len(_las_en(tmp_path, genrer=genrer).genrer) == len(genrer)


# --- Social länk (contracts/innehallsmodell.md, *Gemensamt*) -----------------------------------

GILTIGA_LANKAR = [
    ("instagram", "https://www.instagram.com/djpiggvar"),
    ("instagram", "https://instagram.com/djpiggvar"),
    ("facebook", "https://www.facebook.com/djpiggvar"),
    ("tiktok", "https://www.tiktok.com/@djpiggvar"),
    ("youtube", "https://www.youtube.com/@djpiggvar"),
    ("youtube", "https://youtu.be/abc123"),
    ("soundcloud", "https://soundcloud.com/djpiggvar"),
    ("mixcloud", "https://www.mixcloud.com/djpiggvar/"),
    ("spotify", "https://open.spotify.com/user/djpiggvar"),
    ("annan", "https://example.com/x"),
    ("annan", f"{BAS_URL}/om-oss/"),
]
"""Värdnamnet är tjänstens domän eller en underdomän till den. YouTube har också `youtu.be`."""

FELAKTIGA_LANKAR = [
    pytest.param("instagram", "javascript:alert(1)", id="javascript"),
    pytest.param("annan", "javascript:alert(1)", id="annan_javascript"),
    pytest.param("soundcloud", "http://soundcloud.com/djpiggvar", id="http"),
    pytest.param("annan", "http://example.com/x", id="annan_http"),
    pytest.param("myspace", "https://myspace.com/djpiggvar", id="okand_tjanst"),
    pytest.param("instagram", "https://example.com/x", id="fel_tjanst"),
    pytest.param("spotify", "https://soundcloud.com/djpiggvar", id="annan_tjansts_adress"),
    pytest.param("instagram", "https://instagram.com.example.com/x", id="domanen_som_prefix"),
    pytest.param("instagram", "https://fakeinstagram.com/x", id="domanen_som_suffix"),
    pytest.param("annan", "https://", id="utan_vardnamn"),
]


@pytest.mark.parametrize(("tjanst", "url"), GILTIGA_LANKAR)
def test_social_lank_som_matchar_tjansten_ar_tillaten(tjanst: str, url: str) -> None:
    assert SocialLank(tjanst=tjanst, url=url).url == url


@pytest.mark.parametrize(("tjanst", "url"), FELAKTIGA_LANKAR)
def test_felaktig_social_lank_ar_fel(tjanst: str, url: str) -> None:
    with pytest.raises(FelIInnehall):
        SocialLank(tjanst=tjanst, url=url)


@pytest.mark.parametrize(("tjanst", "url"), FELAKTIGA_LANKAR)
def test_djns_felaktiga_sociala_lank_ger_fel_med_namnet_eller_faltet(
    tmp_path: Path, tjanst: str, url: str
) -> None:
    """Felet nämner DJ:n eller fältet, så att redigeraren hittar det (FR-029)."""
    with pytest.raises(FelIInnehall, match=f"{STIG}|[Ss]ocial"):
        _las_en(tmp_path, sociala_lankar=[{"tjanst": tjanst, "url": url}])


@pytest.mark.parametrize(("tjanst", "url"), GILTIGA_LANKAR)
def test_djns_giltiga_sociala_lank_lases(tmp_path: Path, tjanst: str, url: str) -> None:
    dj = _las_en(tmp_path, sociala_lankar=[{"tjanst": tjanst, "url": url}])

    assert [(lank.tjanst, lank.url) for lank in dj.sociala_lankar] == [(tjanst, url)]
