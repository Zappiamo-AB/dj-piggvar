"""DJ-sidan, DJ-listan på Om oss (T103).

US4-4: en publicerad DJ ger en DJ-sida och finns på Om oss, i sitemap, i `llms.txt` och i den
strukturerade datan (`ProfilePage` med `Person`, och `Person` i Om oss `AboutPage`, research
R12). FR-035: DJ-sidan visar inget pris, ingen tillgänglighet och ingen boka-knapp för DJ:n,
bara en allmän länk till Pris och boka (contracts/sajt.md).
US4-7 prövas i test_us4_omdirigering.py.

Ögonblicksbilden har en DJ, DJ Stig, med fotot `dj-stig` (ägarens beslut 2026-12-26:
`static/bilder/arkiv/img-1477.jpg`), så sidan och kortet visar fotot i stället för
vinylplatshållaren `dp-vinyl` från designsystemets DJProfile och DJCard. Varianterna
`static/bilder/dj-stig-<bredd>.<format>` tas fram med scripts/bildvarianter.py (US4-3).

DJ Stig och fotot läses ur innehållet som sajten byggdes med (`sajtkatalog.py`, T383 (a)), så
att testerna också gäller bygget från Sanity. Testerna av fotot följer innehållet: med foto
visas fotot, och utan foto vinylplatshållaren. Om oss kan ha fler DJ:er än Stig, till exempel
test-DJ:n utan foto som T159 publicerar i testprojektet, så testerna av Om oss prövar Stigs
kort och inte hela sidan (T391).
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
from sajtkatalog import las_innehallet, som_text

ROT = Path(__file__).resolve().parents[2]
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))
STIG = next(dj for dj in las_innehallet(os.environ, "dj") if dj["slug"] == "stig")

BAS_URL = "https://djpiggvar.zappiamo.se"
DJ_SIDAN = "dj/stig/index.html"
DJ_ADRESS = "/dj/stig/"
OM_OSS = "om-oss/index.html"
SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JSON_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL)
TITEL = "DJ Stig | DJ Piggvar"
"""Ägarens beslut 2026-12-26: namnet är "DJ Stig", så titeln säger inte "DJ" två gånger."""
FOTO = STIG.get("foto")
MED_FOTO = pytest.mark.skipif(FOTO is None, reason="DJ Stig har inget foto i innehållet")
UTAN_FOTO = pytest.mark.skipif(FOTO is not None, reason="DJ Stig har ett foto i innehållet")
BILDFORMAT = ("avif", "webp")
"""Formaten som ska finnas utöver JPEG, så att fotot visas snabbt (US4-3)."""
BELOPP = re.compile(r"\d[\d\s\u00a0]* kr\b")
TILLGANGLIGHET = ("dp-cal", "dp-badge")
"""Designsystemets kalender och statusbricka (ledig, få kvar, bokad), som DJ-sidan inte har."""


def _sida(html_sidor: dict[str, str], fil: str) -> str:
    assert fil in html_sidor, f"{fil} finns inte i dist/"
    return html.unescape(html_sidor[fil])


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
    return [dict(re.findall(r'([\w-]+)="([^"]*)"', tagg)) for tagg in taggar]


def _stigs_fotona(markup: str) -> list[dict[str, str]]:
    """Bilderna med alternativtexten för Stigs foto i innehållet."""
    return [bild for bild in _bilder(markup) if bild.get("alt") == FOTO["alt"]["sv"]]


def _stigs_foto(markup: str) -> dict[str, str]:
    """Bilden med alternativtexten för Stigs foto i innehållet."""
    fotona = _stigs_fotona(markup)
    assert len(fotona) == 1, f"hittade {len(fotona)} bilder med alternativtexten för fotot"
    return fotona[0]


def _djkorten(markup: str) -> list[str]:
    """Varje DJ-kort, `<article class="dp-dj">`, i markupen."""
    return re.findall(r'<article class="[^"]*\bdp-dj\b.*?</article>', markup, re.DOTALL)


def _stigs_kort(markup: str) -> str:
    """Kortet med alternativtexten för Stigs foto. Om oss kan ha fler DJ:er, med eller utan
    foto, till exempel test-DJ:n som T159 publicerar i testprojektet (T391)."""
    korten = [kort for kort in _djkorten(markup) if _stigs_fotona(kort)]
    assert len(korten) == 1, f"hittade {len(korten)} DJ-kort med alternativtexten för fotot"
    return korten[0]


def _forsta_stycket(markup: str) -> str:
    """Texten i det första stycket i den första `sajt-sektion`, alltså presentationen."""
    sektion = re.search(r'<section class="sajt-sektion">(.*?)</section>', markup, re.DOTALL)
    assert sektion, "sidan har ingen sajt-sektion"
    stycke = re.search(r"<p\b[^>]*>(.*?)</p>", sektion.group(1), re.DOTALL)
    assert stycke, "presentationen har inget stycke"
    return som_text(stycke.group(1))


def _meta_beskrivning(markup: str) -> str:
    traff = re.search(r'<meta name="description" content="([^"]*)"', markup)
    assert traff, "sidan har ingen meta-beskrivning"
    return traff.group(1)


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


def _personen(objekt: dict[str, Any]) -> list[dict[str, Any]]:
    """Personerna med Stigs namn i ett objekt och i objekten inuti det."""
    return [o for o in _under(objekt) if "Person" in _typer(o) and o.get("name") == STIG["namn"]]


def _stigs_person_pa_dj_sidan(html_sidor: dict[str, str]) -> dict[str, Any]:
    (profilsidan,) = _av_typ(html_sidor, DJ_SIDAN, "ProfilePage")
    huvudsak = profilsidan.get("mainEntity", {})
    assert "Person" in _typer(huvudsak), "ProfilePage saknar mainEntity av typen Person"
    return dict(huvudsak)


def _verksamhetens_id(html_sidor: dict[str, str]) -> str:
    (verksamheten,) = _av_typ(html_sidor, DJ_SIDAN, "EntertainmentBusiness")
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
def test_us4_s4_dj_sidan_har_namnet_som_rubrik(html_sidor: dict[str, str]) -> None:
    rubriker = re.findall(r"<h1\b[^>]*>(.*?)</h1>", _sida(html_sidor, DJ_SIDAN), re.DOTALL)

    assert [som_text(rubrik) for rubrik in rubriker] == [STIG["namn"]]


@pytest.mark.scenario("001", "us4_s4")
@pytest.mark.parametrize("falt", ["kort_presentation", "presentation"])
def test_us4_s4_dj_sidan_visar_presentationen(falt: str, html_sidor: dict[str, str]) -> None:
    assert som_text(STIG[falt]["sv"]) in som_text(_huvudinnehallet(html_sidor, DJ_SIDAN))


@pytest.mark.scenario("001", "us4_s4")
@pytest.mark.parametrize("genre", STIG["genrer"])
def test_us4_s4_dj_sidan_visar_genren(genre: str, html_sidor: dict[str, str]) -> None:
    assert genre in som_text(_huvudinnehallet(html_sidor, DJ_SIDAN))


@pytest.mark.scenario("001", "us4_s4")
@pytest.mark.parametrize("eventtyp", STIG["eventtyper"])
def test_us4_s4_dj_sidan_visar_eventtypen(eventtyp: str, html_sidor: dict[str, str]) -> None:
    assert UI["eventtyper"][eventtyp] in som_text(_huvudinnehallet(html_sidor, DJ_SIDAN))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidans_titel_har_namnet_en_gang(html_sidor: dict[str, str]) -> None:
    assert f"<title>{TITEL}</title>" in _sida(html_sidor, DJ_SIDAN)


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_presentationen_upprepar_inte_ingressen(html_sidor: dict[str, str]) -> None:
    """Ägarens beslut 2026-12-26: brödtextens första stycke är inte ingressen en gång till."""
    forsta_stycket = _forsta_stycket(_huvudinnehallet(html_sidor, DJ_SIDAN))

    assert STIG["kort_presentation"]["sv"] not in forsta_stycket


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_dj_sidan_visar_fotot_med_alternativtexten(html_sidor: dict[str, str]) -> None:
    foto = _stigs_foto(_huvudinnehallet(html_sidor, DJ_SIDAN))

    assert foto["src"].startswith(f"/bilder/{FOTO['fil']}-")
    assert foto["src"].endswith(".jpg")


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
@pytest.mark.parametrize("bildformat", BILDFORMAT)
def test_us4_s4_dj_sidans_foto_finns_i_formatet(
    bildformat: str, html_sidor: dict[str, str]
) -> None:
    kalla = f'<source type="image/{bildformat}" srcset="/bilder/{FOTO["fil"]}-'

    assert kalla in _huvudinnehallet(html_sidor, DJ_SIDAN)


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_dj_sidan_med_foto_visar_inte_vinylplatshallaren(
    html_sidor: dict[str, str],
) -> None:
    assert "dp-vinyl" not in _huvudinnehallet(html_sidor, DJ_SIDAN)


@pytest.mark.scenario("001", "us4_s4")
@UTAN_FOTO
def test_us4_s4_dj_sidan_utan_foto_visar_vinylplatshallaren(html_sidor: dict[str, str]) -> None:
    huvudinnehallet = _huvudinnehallet(html_sidor, DJ_SIDAN)

    assert "dp-vinyl" in huvudinnehallet
    assert "<picture" not in huvudinnehallet


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_utan_artal_visar_inte_dj_sedan(html_sidor: dict[str, str]) -> None:
    """ "DJ sedan" visas bara när året är angivet (designsystemets DJProfile)."""
    assert "DJ sedan" not in som_text(_huvudinnehallet(html_sidor, DJ_SIDAN))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_kort_presentation_ar_meta_beskrivning(html_sidor: dict[str, str]) -> None:
    """contracts/innehallsmodell.md: kort presentation används som meta-beskrivning."""
    beskrivning = _meta_beskrivning(_sida(html_sidor, DJ_SIDAN))

    assert beskrivning == STIG["kort_presentation"]["sv"]


# --- FR-035: inget pris, ingen tillgänglighet och ingen boka-knapp för DJ:n -------------------


@pytest.mark.scenario("001", "us4_s4")
def test_fr035_dj_sidan_visar_inget_pris(html_sidor: dict[str, str]) -> None:
    assert BELOPP.findall(som_text(_huvudinnehallet(html_sidor, DJ_SIDAN))) == []


@pytest.mark.scenario("001", "us4_s4")
@pytest.mark.parametrize("klass", TILLGANGLIGHET)
def test_fr035_dj_sidan_visar_ingen_tillganglighet(klass: str, html_sidor: dict[str, str]) -> None:
    assert klass not in _huvudinnehallet(html_sidor, DJ_SIDAN)


@pytest.mark.scenario("001", "us4_s4")
def test_fr035_dj_sidan_har_inget_formular(html_sidor: dict[str, str]) -> None:
    assert "<form" not in _huvudinnehallet(html_sidor, DJ_SIDAN)


@pytest.mark.scenario("001", "us4_s4")
def test_fr035_dj_sidan_har_bara_en_allman_lank_till_pris_och_boka(
    html_sidor: dict[str, str],
) -> None:
    """Länken går till kalkylatorn utan något om DJ:n, till exempel ingen `?dj=`."""
    lankar = _lankar(_huvudinnehallet(html_sidor, DJ_SIDAN))
    till_pris_och_boka = [lank for lank in lankar if lank.startswith("/pris-och-boka/")]

    assert till_pris_och_boka != [], "DJ-sidan saknar länken till Pris och boka"
    assert set(till_pris_och_boka) == {"/pris-och-boka/"}


# --- US4-4: Om oss -----------------------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_om_oss_lankar_till_dj_sidan(html_sidor: dict[str, str]) -> None:
    assert DJ_ADRESS in _lankar(_huvudinnehallet(html_sidor, OM_OSS))


@pytest.mark.scenario("001", "us4_s4")
@pytest.mark.parametrize("text", [STIG["namn"], STIG["kort_presentation"]["sv"]])
def test_us4_s4_om_oss_har_ett_kort_for_djn(text: str, html_sidor: dict[str, str]) -> None:
    kort = _djkorten(_huvudinnehallet(html_sidor, OM_OSS))

    assert [k for k in kort if text in som_text(k)] != []


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_om_oss_visar_djns_foto(html_sidor: dict[str, str]) -> None:
    foto = _stigs_foto(_huvudinnehallet(html_sidor, OM_OSS))

    assert foto["src"].startswith(f"/bilder/{FOTO['fil']}-")


@pytest.mark.scenario("001", "us4_s4")
@MED_FOTO
def test_us4_s4_om_oss_visar_inte_vinylplatshallaren_for_dj_med_foto(
    html_sidor: dict[str, str],
) -> None:
    """Bara kortet för DJ:n med foto prövas. En DJ utan foto visar vinylplatshållaren på sitt
    eget kort (T391)."""
    assert "dp-vinyl" not in _stigs_kort(_huvudinnehallet(html_sidor, OM_OSS))


# --- US4-4: sitemap och llms.txt ---------------------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_finns_i_sitemap(dist: Path) -> None:
    sitemap = (dist / "sitemap.xml").read_text(encoding="utf-8")

    assert DJ_ADRESS in _sitemapens_sokvagar(sitemap)


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_llms_txt_har_ett_avsnitt_med_djarna(dist: Path) -> None:
    """Formatet i contracts/sajt.md: `- [Namn](adress): kort presentation, genrer`."""
    rader = (dist / "llms.txt").read_text(encoding="utf-8").splitlines()
    borjan = f"- [{STIG['namn']}]({BAS_URL}{DJ_ADRESS}): "
    djns_rader = [rad for rad in rader[rader.index("## DJ:ar") :] if rad.startswith(borjan)]

    assert len(djns_rader) == 1
    assert STIG["kort_presentation"]["sv"] in djns_rader[0]
    assert [genre for genre in STIG["genrer"] if genre not in djns_rader[0]] == []


# --- US4-4: strukturerad data (research R12) --------------------------------------------------


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_dj_sidan_ar_en_profilsida_om_personen(html_sidor: dict[str, str]) -> None:
    person = _stigs_person_pa_dj_sidan(html_sidor)

    assert person.get("name") == STIG["namn"]
    assert person.get("description")


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_personen_kan_genrerna(html_sidor: dict[str, str]) -> None:
    """`knowsAbout` är genrerna (research R12)."""
    person = _stigs_person_pa_dj_sidan(html_sidor)
    knows_about = person.get("knowsAbout", [])

    assert sorted(knows_about if isinstance(knows_about, list) else [knows_about]) == sorted(
        STIG["genrer"]
    )


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_personen_arbetar_for_verksamheten(html_sidor: dict[str, str]) -> None:
    """`worksFor` → `EntertainmentBusiness` (research R12)."""
    person = _stigs_person_pa_dj_sidan(html_sidor)

    assert _ar_verksamheten(person.get("worksFor", {}), _verksamhetens_id(html_sidor))


@pytest.mark.scenario("001", "us4_s4")
def test_us4_s4_om_oss_ar_en_aboutpage_med_djn_som_person(html_sidor: dict[str, str]) -> None:
    """`AboutPage` med en lista av `Person` (research R12, contracts/sajt.md)."""
    (om_sidan,) = _av_typ(html_sidor, OM_OSS, "AboutPage")

    assert len(_personen(om_sidan)) == 1
