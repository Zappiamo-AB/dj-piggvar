"""Katalogen som sajttesterna prövar (FR-029, T114).

Utan miljövariabeln `SAJT_DIST` bygger `conftest.py` en egen katalog från ögonblicksbilden,
som i `make check`. I `publicera.yml` sätts `SAJT_DIST` till katalogen som bygget har gjort
från Sanity (till exempel `SAJT_DIST=dist`), så att det publicerade innehållet klarar samma
kontroller som en kodändring innan det når sajten. En relativ sökväg räknas från
arbetskatalogen.

Företagsuppgifterna som testerna väntar sig läses ur samma fil som bygget använde (ägarens
beslut 2026-12-27, T114): filen i `DJPIGGVAR_FORETAG` när den är satt, annars
`config/foretag.toml` för en katalog i `SAJT_DIST`, som `python -m djpiggvar.ingangar.bygg`,
och `tests/data/foretag.toml` när `conftest.py` bygger från ögonblicksbilden.

Innehållet som testerna jämför med, till exempel datumen ("Senast uppdaterad", FR-052) och
bilderna, läses på samma sätt ur det innehåll som bygget använde (T383 (a), ägarens beslut
2026-12-28): `build/innehall/` för en katalog i `SAJT_DIST`, där bygget från Sanity sparar det
innehåll det hämtade i ögonblicksbildens format, och annars ögonblicksbilden i
`tests/data/innehall`. Saknas `build/innehall/` för en katalog i `SAJT_DIST` blir det fel, så
att testerna inte jämför med fel innehåll.

Miljövariabeln `SAJT_INNEHALL` pekar ut en annan katalog med innehållet, så att flera byggen kan
prövas samtidigt utan att dela `build/innehall/` (T411). Testerna läser namn, adresser och texter
ur innehållet, så att de godtar allt innehåll som en redigerare får publicera.

Stycken jämförs med sidan som text (T390, ägarens beslut 2026-12-28): bygget från Sanity
sparar rik text som HTML, med entiteter och flera `<p>` i ett stycke, medan ögonblicksbilden
har oformaterad text. `stycken_som_text` delar upp ett stycke i sina `<p>` och `som_text` tar
bort taggarna och avkodar entiteterna, för både innehållet och sidan.

Om oss kan ha flera DJ:ar, en eller ingen (T391, T411). `djkortet_till` tar fram kortet för en
viss DJ, med länken till DJ:ns sida, så att testerna inte prövar hela sidan.
"""

import html
import json
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

MILJOVARIABEL = "SAJT_DIST"
FORETAG_VARIABEL = "DJPIGGVAR_FORETAG"
INNEHALL_VARIABEL = "SAJT_INNEHALL"
ROT = Path(__file__).resolve().parents[2]
BYGGETS_FORETAG = ROT / "config" / "foretag.toml"
TESTDATANS_FORETAG = ROT / "tests" / "data" / "foretag.toml"
BYGGETS_INNEHALL = ROT / "build" / "innehall"
TESTDATANS_INNEHALL = ROT / "tests" / "data" / "innehall"
TAGG = re.compile(r"<[^>]+>")
STYCKESGRANS = re.compile(r"<p\b[^>]*>|</p\s*>", re.IGNORECASE)
DJKORT = re.compile(r'<article class="[^"]*\bdp-dj\b.*?</article>', re.DOTALL)


def byggd_katalog(miljo: Mapping[str, str]) -> Path | None:
    """Den redan byggda katalogen i `SAJT_DIST`, eller `None` när variabeln saknas eller är
    tom. En katalog som inte finns ger fel, så att testerna inte prövar fel sajt."""
    varde = miljo.get(MILJOVARIABEL)
    if not varde:
        return None
    katalog = Path(varde).resolve()
    if not katalog.is_dir():
        raise FileNotFoundError(f"{MILJOVARIABEL}={varde}: katalogen finns inte.")
    return katalog


def foretagets_fil(miljo: Mapping[str, str]) -> Path:
    """Filen med företagsuppgifterna som sajten byggdes med."""
    vald = miljo.get(FORETAG_VARIABEL)
    if vald:
        return Path(vald).resolve()
    if miljo.get(MILJOVARIABEL):
        return BYGGETS_FORETAG
    return TESTDATANS_FORETAG


def las_foretaget(miljo: Mapping[str, str]) -> dict[str, Any]:
    """Företagsuppgifterna i filen som sajten byggdes med."""
    with foretagets_fil(miljo).open("rb") as fil:
        return tomllib.load(fil)


def innehallets_katalog(miljo: Mapping[str, str], byggets: Path = BYGGETS_INNEHALL) -> Path:
    """Katalogen med innehållet som sajten byggdes med, i ögonblicksbildens format. `byggets`
    är katalogen där bygget sparar innehållet det hämtade. `SAJT_INNEHALL` går före den."""
    if not miljo.get(MILJOVARIABEL):
        return TESTDATANS_INNEHALL
    katalog = Path(miljo.get(INNEHALL_VARIABEL) or byggets).resolve()
    if not katalog.is_dir():
        raise FileNotFoundError(f"{MILJOVARIABEL} är satt, men {katalog} finns inte.")
    return katalog


def utan_blanksteg_runt(varde: Any) -> Any:
    """Värdet med varje text utan blanksteg och radbrytningar först och sist, som bygget
    publicerar dem (contracts/innehallsmodell.md, *Blanksteg runt texten*)."""
    if isinstance(varde, str):
        return varde.strip()
    if isinstance(varde, list):
        return [utan_blanksteg_runt(del_) for del_ in varde]
    if isinstance(varde, dict):
        return {falt: utan_blanksteg_runt(del_) for falt, del_ in varde.items()}
    return varde


def las_innehallet(miljo: Mapping[str, str], typ: str) -> Any:
    """Dokumenten av typen, `<typ>.json`, i innehållet som sajten byggdes med."""
    fil = innehallets_katalog(miljo) / f"{typ}.json"
    return utan_blanksteg_runt(json.loads(fil.read_text(encoding="utf-8")))


def las_ogonblicksbilden(typ: str) -> Any:
    """Dokumenten av typen i ögonblicksbilden, för tester som bygger en egen sajt från den."""
    return json.loads((TESTDATANS_INNEHALL / f"{typ}.json").read_text(encoding="utf-8"))


def djens_adress(dj: Mapping[str, Any]) -> str:
    """DJ-sidans adress (contracts/sajt.md)."""
    return f"/dj/{dj['slug']}/"


def djarnas_adresser(miljo: Mapping[str, str]) -> list[str]:
    """Adressen till varje DJ-sida, tom när innehållet inte har någon DJ."""
    return [djens_adress(dj) for dj in las_innehallet(miljo, "dj")]


def som_text(markup: str) -> str:
    """Texten i markupen utan taggar, med entiteterna avkodade och blanktecknen som ett
    mellanslag. Taggarna tas bort före avkodningen, så att `&lt;` blir text."""
    return " ".join(html.unescape(TAGG.sub(" ", markup)).split())


def stycken_som_text(markup: str) -> list[str]:
    """Varje `<p>` i markupen som text, utan de tomma. Text utan `<p>` är ett stycke."""
    stycken = [som_text(del_) for del_ in STYCKESGRANS.split(markup)]
    return [stycke for stycke in stycken if stycke]


def djkorten(markup: str) -> list[str]:
    """Varje DJ-kort, `<article class="dp-dj">`, i markupen."""
    return DJKORT.findall(markup)


def djkortet_med_fotot(markup: str, alternativtext: str) -> str:
    """Det enda DJ-kortet med en bild med alternativtexten. Markupen är avkodad med
    `html.unescape`, som sidorna i sajttesterna."""
    korten = [kort for kort in djkorten(markup) if f'alt="{alternativtext}"' in kort]
    assert len(korten) == 1, f"hittade {len(korten)} DJ-kort med fotot {alternativtext!r}"
    return korten[0]


def djkortet_till(markup: str, adress: str) -> str:
    """Det enda DJ-kortet med en länk till DJ-sidan."""
    korten = [kort for kort in djkorten(markup) if f'href="{adress}"' in kort]
    assert len(korten) == 1, f"hittade {len(korten)} DJ-kort med länk till {adress}"
    return korten[0]
