"""Validering av en bokningsförfrågan från JSON och formulär (T058, data-model §5, US2-5, US2-8).

Felen anges per fält med ett text-id i språkfilen, så att formuläret kan markera felet vid
fältet. Inget av det här rör prisreglerna. De kontrolleras när priset räknas om.
"""

from datetime import date, time
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    FORFRAGAN_FELTEXTER,
    Eventuppgifter,
    Faktureringsuppgifter,
    Kontaktuppgifter,
    OgiltigForfragan,
    Referens,
    las_bokningsforfragan,
)
from djpiggvar.gemensamt.doman.organisationsnummer import Organisationsnummer


def _felfalt(data: dict[str, Any]) -> list[str]:
    """Fälten som har fel, i den ordning felen anges."""
    with pytest.raises(OgiltigForfragan) as fangat:
        las_bokningsforfragan(data)
    return [fel.falt for fel in fangat.value.fel]


def test_giltig_forfragan_fran_privatperson(privat: dict[str, Any]) -> None:
    inskick = las_bokningsforfragan(privat)

    assert inskick.uppgifter.kontakt == Kontaktuppgifter(
        namn="Testa Testsson",
        epost="testa@exempel.se",
        telefon="070-123 45 67",
        kundtyp="privat",
    )
    assert inskick.uppgifter.fakturering is None
    assert inskick.uppgifter.event == Eventuppgifter(
        eventtyp="privatfest",
        datum=date(2027, 6, 12),
        starttid=time(20, 0),
        timmar=3,
        postnummer="582 22",
        tillval=frozenset(),
        adress="Storgatan 1, Linköping",
        antal_gaster=None,
        fritext=None,
    )
    assert inskick.uppgifter.samtycke is True
    assert inskick.prisforfragan.timmar == 3
    assert inskick.webbplats == ""


def test_giltig_forfragan_fran_foretag_ger_faktureringsuppgifter(foretag: dict[str, Any]) -> None:
    inskick = las_bokningsforfragan(foretag)

    assert inskick.uppgifter.fakturering == Faktureringsuppgifter(
        foretagsnamn="Testbolaget AB",
        organisationsnummer=Organisationsnummer("556677-8899"),
        fakturaadress="Box 1, 581 01 Linköping",
        fakturareferens="Projekt 42",
        faktura_epost="faktura@exempel.se",
    )


def test_faktureringsuppgifter_sparas_inte_for_privatperson(foretag: dict[str, Any]) -> None:
    """FR-045: bara företag har faktureringsuppgifter, även om fälten råkar vara ifyllda."""
    inskick = las_bokningsforfragan({**foretag, "kundtyp": "privat"})

    assert inskick.uppgifter.fakturering is None


def test_privatperson_far_inga_fel_i_faktureringsfalten(privat: dict[str, Any]) -> None:
    """Utan JavaScript syns gruppen Fakturering alltid, så en privatperson kan råka fylla i den."""
    data = {**privat, "organisationsnummer": "123", "faktura_epost": "faktura@"}

    assert las_bokningsforfragan(data).uppgifter.fakturering is None


def test_formular_med_tomma_valfria_falt_och_samtycke_on(privat: dict[str, Any]) -> None:
    formular = {
        **privat,
        "timmar": "3",
        "samtycke": "on",
        "antal_gaster": "120",
        "fritext": "",
        "fakturareferens": "",
        "faktura_epost": "",
        "visad_summa_inkl_moms": "",
        "prisversion": "",
        "webbplats": "",
    }
    inskick = las_bokningsforfragan(formular)

    assert inskick.uppgifter.event.antal_gaster == 120
    assert inskick.uppgifter.event.fritext is None
    assert inskick.visad_summa_inkl_moms is None
    assert inskick.prisversion is None


def test_text_trimmas_och_jamforelsefalten_foljer_med(privat: dict[str, Any]) -> None:
    data = {
        **privat,
        "namn": "  Testa Testsson  ",
        "fritext": " Vi vill ha mycket disco. ",
        "visad_summa_inkl_moms": 5000,
        "prisversion": "3f9a1c0b7d2e",
    }
    inskick = las_bokningsforfragan(data)

    assert inskick.uppgifter.kontakt.namn == "Testa Testsson"
    assert inskick.uppgifter.event.fritext == "Vi vill ha mycket disco."
    assert inskick.visad_summa_inkl_moms == 5000
    assert inskick.prisversion == "3f9a1c0b7d2e"


def test_visad_summa_fran_formularet_lases_som_heltal(privat: dict[str, Any]) -> None:
    inskick = las_bokningsforfragan({**privat, "visad_summa_inkl_moms": " 5000 "})

    assert inskick.visad_summa_inkl_moms == 5000


@pytest.mark.parametrize("summa", [5000.5, "5 000 kr", True, [5000], {"summa": 5000}])
def test_ogiltig_visad_summa_raknas_som_att_den_saknas(
    privat: dict[str, Any], summa: object
) -> None:
    """Summan används bara för att jämföra (research R10). Ett konstigt värde är inget fel."""
    assert (
        las_bokningsforfragan({**privat, "visad_summa_inkl_moms": summa}).visad_summa_inkl_moms
        is None
    )


@pytest.mark.parametrize("prisversion", [3, None, ["3f9a1c0b7d2e"]])
def test_ogiltig_prisversion_raknas_som_att_den_saknas(
    privat: dict[str, Any], prisversion: object
) -> None:
    assert las_bokningsforfragan({**privat, "prisversion": prisversion}).prisversion is None


def test_ifylld_honeypot_ar_inget_valideringsfel(privat: dict[str, Any]) -> None:
    """Spam avvisas av skyddet mot missbruk, som svarar som vid lyckat inskick (US2-7)."""
    assert las_bokningsforfragan({**privat, "webbplats": "https://spam.example"}).webbplats


@pytest.mark.parametrize("varde", [1, True, ["spam"], {"url": "spam"}])
def test_honeypot_med_annat_an_text_raknas_som_ifylld(
    privat: dict[str, Any], varde: object
) -> None:
    """En spambot som skickar ett konstigt värde ska få samma tysta svar som annan spam (US2-7)."""
    assert las_bokningsforfragan({**privat, "webbplats": varde}).webbplats


def test_honeypot_som_saknas_eller_ar_null_ar_tom(privat: dict[str, Any]) -> None:
    assert las_bokningsforfragan(privat).webbplats == ""
    assert las_bokningsforfragan({**privat, "webbplats": None}).webbplats == ""


def test_skicka_igen_lases_som_referens(privat: dict[str, Any]) -> None:
    """FR-056: referensen i frågan som besökaren har svarat ja på, från JSON och formulär."""
    inskick = las_bokningsforfragan({**privat, "skicka_igen": "DP-7K3M9Q"})
    assert inskick.skicka_igen == Referens("DP-7K3M9Q")


def test_skicka_igen_som_saknas_ar_none(privat: dict[str, Any]) -> None:
    assert las_bokningsforfragan(privat).skicka_igen is None


@pytest.mark.parametrize(
    "varde", ["", "inte-en-referens", "dp-7k3m9q", "DP-7K3M9", "DP-7K3M9QX", "DP-ILOU00", 42, None]
)
def test_skicka_igen_utanfor_monstret_raknas_som_att_det_saknas(
    privat: dict[str, Any], varde: object
) -> None:
    """Ägarens beslut 2026-12-13 (T070): inget valideringsfel, fältet behandlas som saknat."""
    assert las_bokningsforfragan({**privat, "skicka_igen": varde}).skicka_igen is None


@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_obligatoriska_falt_som_saknas_markeras_vart_och_ett() -> None:
    assert _felfalt({}) == [
        "eventtyp",
        "datum",
        "starttid",
        "timmar",
        "postnummer",
        "namn",
        "epost",
        "telefon",
        "kundtyp",
        "adress",
        "samtycke",
    ]


@pytest.mark.parametrize(
    "epost",
    [
        "",
        "testa",
        "testa@",
        "@exempel.se",
        "testa@exempel",
        "testa testsson@exempel.se",
        "testa@@exempel.se",
        "a" * 245 + "@exempel.se",
    ],
)
@pytest.mark.scenario("001", "us2_s5")
def test_us2_s5_ogiltig_epost_markeras_vid_faltet(privat: dict[str, Any], epost: str) -> None:
    assert _felfalt({**privat, "epost": epost}) == ["epost"]


@pytest.mark.parametrize(
    ("falt", "varde"),
    [
        ("namn", "   "),
        ("namn", "a" * 101),
        ("telefon", "070"),
        ("telefon", "070-123 45 67 ankn 2"),
        ("telefon", "1" * 21),
        ("kundtyp", "forening"),
        ("adress", ""),
        ("adress", "a" * 201),
        ("antal_gaster", 0),
        ("antal_gaster", 2001),
        ("antal_gaster", "många"),
        ("fritext", "a" * 2001),
        ("samtycke", False),
        ("samtycke", "off"),
    ],
)
def test_fel_varde_markeras_vid_faltet(privat: dict[str, Any], falt: str, varde: object) -> None:
    assert _felfalt({**privat, falt: varde}) == [falt]


def test_fel_i_eventet_och_kontakten_anges_tillsammans(privat: dict[str, Any]) -> None:
    assert _felfalt({**privat, "datum": "", "epost": "testa"}) == ["datum", "epost"]


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_foretag_utan_organisationsnummer_och_fakturaadress(
    foretag: dict[str, Any],
) -> None:
    data = {**foretag, "foretagsnamn": " ", "organisationsnummer": ""}
    del data["fakturaadress"]

    assert _felfalt(data) == ["foretagsnamn", "organisationsnummer", "fakturaadress"]


def _text_id_for_organisationsnummer(data: dict[str, Any]) -> str:
    with pytest.raises(OgiltigForfragan) as fangat:
        las_bokningsforfragan(data)
    (fel,) = [f for f in fangat.value.fel if f.falt == "organisationsnummer"]
    return fel.text_id


@pytest.mark.parametrize("nummer", ["55667788", "556677-88999", "abcdef-ghij"])
@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_organisationsnummer_med_fel_format(foretag: dict[str, Any], nummer: str) -> None:
    data = {**foretag, "organisationsnummer": nummer}

    assert _felfalt(data) == ["organisationsnummer"]
    assert _text_id_for_organisationsnummer(data) == "fel.forfragan.organisationsnummer"


@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_organisationsnummer_med_fel_kontrollsiffra(foretag: dict[str, Any]) -> None:
    data = {**foretag, "organisationsnummer": "556677-8890"}

    assert _felfalt(data) == ["organisationsnummer"]
    assert (
        _text_id_for_organisationsnummer(data) == "fel.forfragan.organisationsnummer_kontrollsiffra"
    )


@pytest.mark.parametrize(
    ("falt", "varde"),
    [
        ("foretagsnamn", "a" * 101),
        ("fakturaadress", "a" * 301),
        ("fakturareferens", "a" * 101),
        ("faktura_epost", "faktura@"),
    ],
)
@pytest.mark.scenario("001", "us2_s8")
def test_us2_s8_fel_i_faktureringsuppgifterna(
    foretag: dict[str, Any], falt: str, varde: str
) -> None:
    assert _felfalt({**foretag, falt: varde}) == [falt]


def test_felen_har_ett_text_id_per_falt() -> None:
    falten = (
        "namn",
        "epost",
        "telefon",
        "kundtyp",
        "foretagsnamn",
        "organisationsnummer",
        "fakturaadress",
        "fakturareferens",
        "faktura_epost",
        "adress",
        "antal_gaster",
        "fritext",
        "samtycke",
    )
    vantade = {f"fel.forfragan.{falt}" for falt in falten}
    vantade.add("fel.forfragan.organisationsnummer_kontrollsiffra")  # T250, US2-8

    assert vantade == FORFRAGAN_FELTEXTER
