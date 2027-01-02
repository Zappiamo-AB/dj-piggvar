"""DJ-sidan, DJ-listan på Om oss (T103).

US4-4: en publicerad DJ ger en DJ-sida och finns på Om oss, i sitemap, i `llms.txt` och i den
strukturerade datan (`ProfilePage` med `Person`, och `Person` i Om oss `AboutPage`, research
R12). FR-035: DJ-sidan visar inget pris, ingen tillgänglighet och ingen boka-knapp för DJ:n,
bara en allmän länk till Pris och boka (contracts/sajt.md).
US4-7 prövas i test_us4_omdirigering.py.

Testerna prövar varje DJ i innehållet som sajten byggdes med (`sajtkatalog.py`, T383 (a), T411),
så att de också gäller bygget från Sanity: en redigerare får byta DJ:ns namn och slug, lägga till
DJ:ar och ta bort dem. Utan DJ:ar hoppas testerna per DJ över, och testerna av listorna kräver då
att ingen DJ-sida finns. Byggen med annat innehåll prövas i test_andrat_innehall.py och
test_bygg_dj_utan_foto.py.

Ögonblicksbilden har en DJ, DJ Stig, med fotot `dj-stig` (ägarens beslut 2026-12-26:
`static/bilder/arkiv/img-1477.jpg`), så sidan och kortet visar fotot i stället för
vinylplatshållaren `dp-vinyl` från designsystemets DJProfile och DJCard. Varianterna
`static/bilder/dj-stig-<bredd>.<format>` tas fram med scripts/bildvarianter.py (US4-3).
Testerna av fotot följer innehållet: med foto visas fotot, och utan foto vinylplatshållaren.
På Om oss prövas DJ:ns eget kort och inte hela sidan (T391).
"""

import html
import json
import os
import re
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sajtkatalog import (
    djarnas_adresser,
    djens_adress,
    djkorten,
    djkortet_till,
    las_innehallet,
    las_ogonblicksbilden,
    som_text,
)

from djpiggvar.ingangar.sokvagar import BAS_URL

ROT = Path(__file__).resolve().parents[2]
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))
Dj = dict[str, Any]
DJARNA: list[Dj] = las_innehallet(os.environ, "dj")

OM_OSS = "om-oss/index.html"
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)


def _per_dj(djar: list[Dj]) -> pytest.MarkDecorator:
    """Ett test per DJ. Är listan tom hoppar pytest över testet."""
    return pytest.mark.parametrize("dj", djar, ids=[dj["slug"] for dj in djar])


def _per_dj_och_varde(falt: str) -> pytest.MarkDecorator:
    """Ett test per DJ och värde i fältet, till exempel per genre."""
    paren = [(dj, varde) for dj in DJARNA for varde in dj.get(falt) or []]
    namnen = [f"{dj['slug']}-{varde}" for dj, varde in paren]
    return pytest.mark.parametrize(("dj", "varde"), paren, ids=namnen)


VARJE_DJ = _per_dj(DJARNA)
MED_FOTO = _per_dj([dj for dj in DJARNA if dj.get("foto")])
UTAN_FOTO = _per_dj([dj for dj in DJARNA if not dj.get("foto")])
BILDFORMAT = ("avif", "webp")
"""Formaten som ska finnas utöver JPEG, så att fotot visas snabbt (US4-3)."""
BELOPP = re.compile(r"\d[\d\s\u00a0]* kr\b")
TILLGANGLIGHET = ("dp-cal", "dp-badge")
"""Designsystemets kalender och statusbricka (ledig, få kvar, bokad), som DJ-sidan inte har."""


def _sida(html_sidor: dict[str, str], fil: str) -> str:
    assert fil in html_sidor, f"{fil} finns inte i dist/"
    return html_sidor[fil]


def _dj_sidan(dj: Dj) -> str:
    """Filen i dist/ för DJ-sidan."""
    return f"{djens_adress(dj).strip('/')}/index.html"


def _huvudinnehallet(html_sidor: dict[str, str], fil: str) -> str:
    """Sidans `<main>`, utan sidhuvudet och sidfoten som finns på alla sidor."""
    traff = re.search(r"<main\b.*?</main>", _sida(html_sidor, fil), re.DOTALL)
    assert traff, f"{fil} har ingen <main>"
    return traff.group(0)


def _lankar(markup: str) -> list[str]:
    return re.findall(r'<a\b[^>]*\bhref="([^"]*)"', markup)


def _bilder(markup: str) -> list[dict[str, str]]:
    """Attributen för varje `<img>` i markupen."""
    taggar = re.findall(r"<img\b[^>]*>", markup)
    return [_attributen(tagg) for tagg in taggar]


def _attributen(tagg: str) -> dict[str, str]:
    """Attributen i taggen, med entiteterna avkodade efter uppdelningen."""
    return {namn: html.unescape(varde) for namn, varde in re.findall(r'([\w-]+)="([^"]*)"', tagg)}


def _djns_foto(markup: str, dj: Dj) -> dict[str, str]:
    """Bilden i markupen med alternativtexten för DJ:ns foto i innehållet."""
    alternativtext = dj["foto"]["alt"]["sv"]
    fotona = [bild for bild in _bilder(markup) if bild.get("alt") == alternativtext]
    assert len(fotona) == 1, f"hittade {len(fotona)} bilder med alternativtexten för fotot"
    return fotona[0]


def _presentationen(markup: str) -> str:
    """Texten i den första `sajt-sektion`, alltså presentationen."""
    sektion = re.search(r'<section class="sajt-sektion">(.*?)</section>', markup, re.DOTALL)
    assert sektion, "sidan har ingen sajt-sektion"
    return som_text(sektion.group(1))


def _meta_beskrivning(markup: str) -> str:
    traff = re.search(r'<meta name="description" content="([^"]*)"', markup)
    assert traff, "sidan har ingen meta-beskrivning"
    return html.unescape(traff.group(1))


def _under(varde: Any) -> Iterator[dict[str, Any]]:
    """Alla objekt i ett JSON-LD-värde och i objekten inuti det, på alla nivåer."""
    if isinstance(varde, dict):
        yield varde
        yield from _under(list(varde.values()))
    elif isinstance(varde, list):
        for del_ in varde:
            yield from _under(del_)


def _typer(objekt: dict[str, Any]) -> list[str]:
    typ = objekt.get("@type", [])
    return typ if isinstance(typ, list) else [typ]


def _av_typ(html_sidor: dict[str, str], fil: str, typ: str) -> list[dict[str, Any]]:
    block = [json.loads(text) for text in JSON_LD.findall(_sida(html_sidor, fil))]
    return [objekt for objekt in _under(block) if typ in _typer(objekt)]


def _personerna(objekt: dict[str, Any]) -> list[tuple[Any, Any]]:
    """Namnet och adressen för varje `Person` i ett objekt och i objekten inuti det."""
    return [(o.get("name"), o.get("url")) for o in _under(objekt) if "Person" in _typer(o)]


def _personen_pa_dj_sidan(html_sidor: dict[str, str], dj: Dj) -> dict[str, Any]:
    (profilsidan,) = _av_typ(html_sidor, _dj_sidan(dj), "ProfilePage")
    huvudsak = profilsidan.get("mainEntity", {})
    assert "Person" in _typer(huvudsak), "ProfilePage saknar mainEntity av typen Person"
    return dict(huvudsak)


def _personen_pa_om_oss(html_sidor: dict[str, str], dj: Dj) -> dict[str, Any]:
    (om_sidan,) = _av_typ(html_sidor, OM_OSS, "AboutPage")
    djns_url = BAS_URL + djens_adress(dj)
    (personen,) = [
        o for o in _under(om_sidan) if "Person" in _typer(o) and o.get("url") == djns_url
    ]
    return personen


def _verksamhetens_id(html_sidor: dict[str, str], fil: str) -> str:
    (verksamheten,) = _av_typ(html_sidor, fil, "EntertainmentBusiness")
    return str(verksamheten.get("@id"))


def _ar_verksamheten(varde: dict[str, Any], verksamhetens_id: str) -> bool:
    """`worksFor` är verksamheten själv eller en hänvisning till dess `@id` (research R12)."""
    return "EntertainmentBusiness" in _typer(varde) or varde.get("@id") == verksamhetens_id


def _sitemapens_sokvagar(sitemap: str) -> list[str]:
    rot = ET.fromstring(sitemap)
    adresser = [str(url.findtext(f"{SITEMAP}loc")) for url in rot.iter(f"{SITEMAP}url")]
    return [adress.removeprefix(BAS_URL) for adress in adresser]


# --- US4-4: DJ-sidan ------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_dj_sidan_har_namnet_som_rubrik(dj: Dj, html_sidor: dict[str, str]) -> None:
    rubriker = re.findall(r"<h1\b[^>]*>(.*?)</h1>", _sida(html_sidor, _dj_sidan(dj)), re.DOTALL)

    assert [som_text(rubrik) for rubrik in rubriker] == [dj["namn"]]


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
@pytest.mark.parametrize("falt", ["kort_presentation", "presentation"])
def test_us4_s4_dj_sidan_visar_presentationen(
    dj: Dj, falt: str, html_sidor: dict[str, str]
) -> None:
    assert som_text(dj[falt]["sv"]) in som_text(_huvudinnehallet(html_sidor, _dj_sidan(dj)))


@pytest.mark.scenario("001", "us4_s4")
@_per_dj_och_varde("genrer")
def test_us4_s4_dj_sidan_visar_genren(dj: Dj, varde: str, html_sidor: dict[str, str]) -> None:
    assert varde in som_text(_huvudinnehallet(html_sidor, _dj_sidan(dj)))


@pytest.mark.scenario("001", "us4_s4")
@_per_dj_och_varde("eventtyper")
def test_us4_s4_dj_sidan_visar_eventtypen(dj: Dj, varde: str, html_sidor: dict[str, str]) -> None:
    assert UI["eventtyper"][varde] in som_text(_huvudinnehallet(html_sidor, _dj_sidan(dj)))


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_dj_sidans_titel_har_namnet_en_gang(dj: Dj, html_sidor: dict[str, str]) -> None:
    """Ägarens beslut 2026-12-26: titeln är DJ:ns namn och varumärket, till exempel
    "DJ Stig | DJ Piggvar", så den säger inte "DJ" en gång till före namnet."""
    titlar = re.findall(r"<title>(.*?)</title>", _sida(html_sidor, _dj_sidan(dj)), re.DOTALL)

    assert [som_text(titel) for titel in titlar] == [f"{som_text(dj['namn'])} | DJ Piggvar"]


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_presentationen_upprepar_inte_ingressen(dj: Dj, html_sidor: dict[str, str]) -> None:
    """Ägarens beslut 2026-12-26: brödtexten är presentationen, utan ingressen en gång till."""
    presentationen = _presentationen(_huvudinnehallet(html_sidor, _dj_sidan(dj)))

    assert presentationen == som_text(dj["presentation"]["sv"])


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_ogonblicksbildens_presentation_borjar_inte_med_ingressen() -> None:
    """Samma beslut för texten i ögonblicksbilden, som redigeraren annars själv väljer."""
    djar = las_ogonblicksbilden("dj")

    assert djar != []
    assert [
        dj["namn"] for dj in djar if dj["kort_presentation"]["sv"] in dj["presentation"]["sv"]
    ] == []


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_dj_sidan_visar_fotot_med_alternativtexten(
    dj: Dj, html_sidor: dict[str, str]
) -> None:
    foto = _djns_foto(_huvudinnehallet(html_sidor, _dj_sidan(dj)), dj)

    assert foto["src"].startswith(f"/bilder/{dj['foto']['fil']}-")
    assert foto["src"].endswith(".jpg")


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
@pytest.mark.parametrize("bildformat", BILDFORMAT)
def test_us4_s4_dj_sidans_foto_finns_i_formatet(
    dj: Dj, bildformat: str, html_sidor: dict[str, str]
) -> None:
    kalla = f'<source type="image/{bildformat}" srcset="/bilder/{dj["foto"]["fil"]}-'

    assert kalla in _huvudinnehallet(html_sidor, _dj_sidan(dj))


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_dj_sidan_med_foto_visar_inte_vinylplatshallaren(
    dj: Dj,
    html_sidor: dict[str, str],
) -> None:
    assert "dp-vinyl" not in _huvudinnehallet(html_sidor, _dj_sidan(dj))


@pytest.mark.scenario("001", "us4_s4")
@UTAN_FOTO
def test_us4_s4_dj_sidan_utan_foto_visar_vinylplatshallaren(
    dj: Dj, html_sidor: dict[str, str]
) -> None:
    huvudinnehallet = _huvudinnehallet(html_sidor, _dj_sidan(dj))

    assert "dp-vinyl" in huvudinnehallet
    assert "<picture" not in huvudinnehallet


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_dj_sidan_visar_dj_sedan_bara_med_artal(dj: Dj, html_sidor: dict[str, str]) -> None:
    """ "DJ sedan 2009" visas bara när året är angivet (FR-034, designsystemets DJProfile)."""
    huvudinnehallet = _huvudinnehallet(html_sidor, _dj_sidan(dj))
    sedan = re.findall(r'<span class="dp-profile__since">(.*?)</span>', huvudinnehallet)

    artal = dj.get("spelar_sedan")

    assert sedan == ([f"DJ sedan {artal}"] if artal else [])


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_kort_presentation_ar_meta_beskrivning(dj: Dj, html_sidor: dict[str, str]) -> None:
    """contracts/innehallsmodell.md: kort presentation används som meta-beskrivning."""
    beskrivning = _meta_beskrivning(_sida(html_sidor, _dj_sidan(dj)))

    assert beskrivning == dj["kort_presentation"]["sv"]


# --- FR-035: inget pris, ingen tillgänglighet och ingen boka-knapp för DJ:n -------------------


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_fr035_dj_sidan_visar_inget_pris(dj: Dj, html_sidor: dict[str, str]) -> None:
    assert BELOPP.findall(som_text(_huvudinnehallet(html_sidor, _dj_sidan(dj)))) == []


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
@pytest.mark.parametrize("klass", TILLGANGLIGHET)
def test_fr035_dj_sidan_visar_ingen_tillganglighet(
    dj: Dj, klass: str, html_sidor: dict[str, str]
) -> None:
    assert klass not in _huvudinnehallet(html_sidor, _dj_sidan(dj))


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_fr035_dj_sidan_har_inget_formular(dj: Dj, html_sidor: dict[str, str]) -> None:
    assert "<form" not in _huvudinnehallet(html_sidor, _dj_sidan(dj))


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_fr035_dj_sidan_har_bara_en_allman_lank_till_pris_och_boka(
    dj: Dj,
    html_sidor: dict[str, str],
) -> None:
    """Länken går till kalkylatorn utan något om DJ:n, till exempel ingen `?dj=`."""
    lankar = _lankar(_huvudinnehallet(html_sidor, _dj_sidan(dj)))
    till_pris_och_boka = [lank for lank in lankar if lank.startswith("/pris-och-boka/")]

    assert till_pris_och_boka != [], "DJ-sidan saknar länken till Pris och boka"
    assert set(till_pris_och_boka) == {"/pris-och-boka/"}


# --- US4-4: Om oss -----------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_om_oss_lankar_till_dj_sidan(dj: Dj, html_sidor: dict[str, str]) -> None:
    assert djens_adress(dj) in _lankar(_huvudinnehallet(html_sidor, OM_OSS))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_om_oss_har_ett_kort_per_dj(html_sidor: dict[str, str]) -> None:
    """Inga kort när ingen DJ är publicerad."""
    assert len(djkorten(_huvudinnehallet(html_sidor, OM_OSS))) == len(DJARNA)


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_om_oss_har_ett_kort_for_djn(dj: Dj, html_sidor: dict[str, str]) -> None:
    kortet = som_text(djkortet_till(_huvudinnehallet(html_sidor, OM_OSS), djens_adress(dj)))

    assert som_text(dj["namn"]) in kortet
    assert som_text(dj["kort_presentation"]["sv"]) in kortet


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_om_oss_visar_djns_foto(dj: Dj, html_sidor: dict[str, str]) -> None:
    kortet = djkortet_till(_huvudinnehallet(html_sidor, OM_OSS), djens_adress(dj))
    foto = _djns_foto(kortet, dj)

    assert foto["src"].startswith(f"/bilder/{dj['foto']['fil']}-")


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_om_oss_visar_inte_vinylplatshallaren_for_dj_med_foto(
    dj: Dj,
    html_sidor: dict[str, str],
) -> None:
    """Bara kortet för DJ:n med foto prövas. En DJ utan foto visar vinylplatshållaren på sitt
    eget kort (T391)."""
    kortet = djkortet_till(_huvudinnehallet(html_sidor, OM_OSS), djens_adress(dj))

    assert "dp-vinyl" not in kortet


# --- US4-4: sitemap och llms.txt ---------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_finns_i_sitemap(dist: Path) -> None:
    """Varje DJ i innehållet finns i sitemap, och ingen annan DJ-sida."""
    sokvagar = _sitemapens_sokvagar((dist / "sitemap.xml").read_text(encoding="utf-8"))
    dj_sidorna = [sokvag for sokvag in sokvagar if sokvag.startswith("/dj/")]

    assert sorted(dj_sidorna) == sorted(djarnas_adresser(os.environ))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_llms_txt_har_avsnittet_med_djar_nar_det_finns_djar(dist: Path) -> None:
    """Avsnittet utelämnas när ingen DJ är publicerad (T372)."""
    rader = (dist / "llms.txt").read_text(encoding="utf-8").splitlines()

    assert rader.count("## DJ:ar") == (1 if DJARNA else 0)


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_llms_txt_har_ett_avsnitt_med_djarna(dj: Dj, dist: Path) -> None:
    """Formatet i contracts/sajt.md: `- [Namn](adress): kort presentation, genrer`."""
    rader = (dist / "llms.txt").read_text(encoding="utf-8").splitlines()
    borjan = f"- [{dj['namn']}]({BAS_URL}{djens_adress(dj)}): "
    djns_rader = [rad for rad in rader[rader.index("## DJ:ar") :] if rad.startswith(borjan)]

    assert len(djns_rader) == 1
    assert dj["kort_presentation"]["sv"] in djns_rader[0]
    assert [genre for genre in dj.get("genrer") or [] if genre not in djns_rader[0]] == []


# --- US4-4: strukturerad data (research R12) --------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_dj_sidan_ar_en_profilsida_om_personen(dj: Dj, html_sidor: dict[str, str]) -> None:
    person = _personen_pa_dj_sidan(html_sidor, dj)

    assert person.get("name") == dj["namn"]
    assert person.get("description")


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_personen_kan_genrerna(dj: Dj, html_sidor: dict[str, str]) -> None:
    """`knowsAbout` är genrerna (research R12)."""
    person = _personen_pa_dj_sidan(html_sidor, dj)
    knows_about = person.get("knowsAbout", [])

    assert sorted(knows_about if isinstance(knows_about, list) else [knows_about]) == sorted(
        dj.get("genrer") or []
    )


@pytest.mark.scenario("001", "us4_s4")
@VARJE_DJ
def test_us4_s4_personen_arbetar_for_verksamheten(dj: Dj, html_sidor: dict[str, str]) -> None:
    """`worksFor` → `EntertainmentBusiness` (research R12)."""
    person = _personen_pa_dj_sidan(html_sidor, dj)

    assert _ar_verksamheten(
        person.get("worksFor", {}), _verksamhetens_id(html_sidor, _dj_sidan(dj))
    )


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_om_oss_ar_en_aboutpage_med_djn_som_person(html_sidor: dict[str, str]) -> None:
    """`AboutPage` med en `Person` per DJ (research R12, contracts/sajt.md)."""
    (om_sidan,) = _av_typ(html_sidor, OM_OSS, "AboutPage")

    djarna = [(dj["namn"], BAS_URL + djens_adress(dj)) for dj in DJARNA]

    assert sorted(_personerna(om_sidan)) == sorted(djarna)


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_personen_pa_dj_sidan_har_fotot_som_bild(dj: Dj, html_sidor: dict[str, str]) -> None:
    """Hel adress till fotots JPEG, samma som sidan visar (research R12, *Ändring 2027-01-02*,
    T459)."""
    foto = _djns_foto(_huvudinnehallet(html_sidor, _dj_sidan(dj)), dj)

    assert _personen_pa_dj_sidan(html_sidor, dj).get("image") == BAS_URL + foto["src"]


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_personen_pa_om_oss_har_fotot_som_bild(dj: Dj, html_sidor: dict[str, str]) -> None:
    kortet = djkortet_till(_huvudinnehallet(html_sidor, OM_OSS), djens_adress(dj))
    foto = _djns_foto(kortet, dj)

    assert _personen_pa_om_oss(html_sidor, dj).get("image") == BAS_URL + foto["src"]


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_personens_bild_finns_i_dist(dj: Dj, dist: Path, html_sidor: dict[str, str]) -> None:
    bilden = _personen_pa_dj_sidan(html_sidor, dj).get("image", "")

    assert bilden.startswith(f"{BAS_URL}/bilder/")
    assert (dist / bilden.removeprefix(f"{BAS_URL}/")).is_file()


@pytest.mark.scenario("001", "us4_s4")
@UTAN_FOTO
def test_us4_s4_personen_utan_foto_har_ingen_bild(dj: Dj, html_sidor: dict[str, str]) -> None:
    """Utan foto utelämnas fältet. Prövas också i test_bygg_strukturerad_data.py."""
    assert "image" not in _personen_pa_dj_sidan(html_sidor, dj)
    assert "image" not in _personen_pa_om_oss(html_sidor, dj)
