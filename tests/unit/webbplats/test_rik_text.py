"""Begränsad rik text som säker HTML (T350, contracts/innehallsmodell.md)."""

import pytest

from djpiggvar.innehall import FelIInnehall
from djpiggvar.webbplats.tillampning.rik_text import som_html


@pytest.mark.parametrize(
    ("text", "forvantat"),
    [
        ("Hej", "<p>Hej</p>"),
        ("<p>Hej</p>", "<p>Hej</p>"),
        ("<p>Hej <strong>du</strong></p>", "<p>Hej <strong>du</strong></p>"),
        ("<ul><li>Ett</li><li>Två</li></ul>", "<ul><li>Ett</li><li>Två</li></ul>"),
        ("<p>a &amp; b &lt; c</p>", "<p>a &amp; b &lt; c</p>"),
    ],
)
def test_tillaten_text_skrivs_ut_som_html(text: str, forvantat: str) -> None:
    assert som_html(text) == forvantat


@pytest.mark.parametrize(
    "mal",
    ["/kontakt/", "https://exempel.se/", "mailto:info@exempel.se"],
)
def test_lank_till_sajten_https_eller_mailto_ar_tillaten(mal: str) -> None:
    assert som_html(f'<p><a href="{mal}">länk</a></p>') == f'<p><a href="{mal}">länk</a></p>'


@pytest.mark.parametrize(
    "text",
    [
        "<h2>Rubrik</h2>",
        "<p onclick='x'>Hej</p>",
        '<a href="/x/" target="_blank">länk</a>',
        "<a>utan mål</a>",
        '<a href="http://exempel.se/">länk</a>',
        '<a href="javascript:alert(1)">länk</a>',
    ],
)
def test_otillaten_tagg_attribut_eller_lank_stoppar_bygget(text: str) -> None:
    with pytest.raises(FelIInnehall):
        som_html(text)


@pytest.mark.parametrize(
    "text",
    [
        "<p>Hej",
        "<p>Hej <strong>du</p>",
        "<ul><li>Ett</ul>",
        '<p><a href="/x/">länk</p>',
    ],
)
def test_tagg_som_inte_stangs_stoppar_bygget(text: str) -> None:
    with pytest.raises(FelIInnehall):
        som_html(text)


@pytest.mark.parametrize(
    "text",
    [
        "<p><strong>Hej</p></strong>",
        "<ul><li>Ett</ul></li>",
        "</p>Hej",
        "Hej</strong>",
    ],
)
def test_tagg_som_stangs_i_fel_ordning_stoppar_bygget(text: str) -> None:
    with pytest.raises(FelIInnehall):
        som_html(text)


@pytest.mark.parametrize("mal", ["//exempel.se/", "//exempel.se/sida"])
def test_lank_som_borjar_med_dubbla_snedstreck_stoppar_bygget(mal: str) -> None:
    with pytest.raises(FelIInnehall):
        som_html(f'<p><a href="{mal}">länk</a></p>')


@pytest.mark.parametrize(
    "mal",
    [
        "/\\evil.example/",
        "/&#9;/evil.example/",
        "/&#10;/evil.example/",
        "/&#13;/evil.example/",
        "/ /evil.example/",
        "https://exempel.se/&#9;sida",
    ],
)
def test_lank_med_bakatstreck_blanksteg_eller_styrtecken_stoppar_bygget(mal: str) -> None:
    with pytest.raises(FelIInnehall):
        som_html(f'<p><a href="{mal}">länk</a></p>')
