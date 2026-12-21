"""Klubbens villkor i prismodellen under kalkylatorn (FR-022, FR-059, T326).

Prismodellen ska beskriva klubbens grundpaket med timmar och innehåll, att inga tillval
ingår och resan per zon, med beloppen från prisreglerna (ägarens beslut 2026-12-22 i PR #164).
Beloppen läses ur `config/prisregler.toml`, så att testerna följer prisreglerna.

Klubbens del av prismodellen är texten från första gången ordet klubb står i avsnittet.
Det som står före är den allmänna prismodellen.
"""

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
PRISREGLER = tomllib.loads((ROT / "config" / "prisregler.toml").read_text(encoding="utf-8"))
UI = tomllib.loads((ROT / "content" / "sv" / "ui.toml").read_text(encoding="utf-8"))

PRIS_OCH_BOKA = "pris-och-boka/index.html"
KLUBB = re.compile(r"klubb", re.IGNORECASE)
BELOPP = re.compile(r"\d kr")

ORTER_PER_ZON = {
    "linkoping": r"Linköping",
    "goteborg_och_molndal": r"Mölndal",
    "ostergotland": r"Östergötland",
    "goteborgsregionen": r"Göteborgsregionen",
    "ovriga_sverige": r"(?i:övriga sverige|andra platser)",
}
"""Orten som raden för zonen nämner, med namnen i FR-022 och FR-059."""


def _klubbens_regler() -> dict[str, Any]:
    return next(r for r in PRISREGLER["eventtypregler"] if r["eventtyp"] == "klubb")


def _klubbens_zoner() -> list[dict[str, Any]]:
    return list(_klubbens_regler()["zoner"])


def _kronor_inkl_moms(belopp_exkl_moms: int) -> str:
    inkl_moms = belopp_exkl_moms * (100 + PRISREGLER["momssats_procent"]) // 100
    return f"{inkl_moms:,}".replace(",", " ") + " kr"


def _prismodell(html: str) -> str:
    traff = re.search(r'<section[^>]*aria-labelledby="prismodell".*?</section>', html, re.DOTALL)
    assert traff, "Prismodellen saknas på sidan"
    return traff.group(0)


def _klubbens_start(prismodell: str) -> int:
    traff = KLUBB.search(prismodell)
    assert traff, "Prismodellen nämner inte klubb"
    return traff.start()


def _klubbens_del(html: str) -> str:
    prismodell = _prismodell(html)
    return prismodell[_klubbens_start(prismodell) :]


def _allmanna_delen(html: str) -> str:
    prismodell = _prismodell(html)
    return prismodell[: _klubbens_start(prismodell)]


def _listrader(html: str) -> list[str]:
    return re.findall(r"<li[^>]*>(.*?)</li>", html, re.DOTALL)


def _rader_om_orten(klubbens_del: str, zon_id: str) -> list[str]:
    ort = re.compile(ORTER_PER_ZON[zon_id])
    return [rad for rad in _listrader(klubbens_del) if ort.search(rad)]


def _resan_ingar(rad: str) -> bool:
    return re.search(r"ingår|\b0 kr", rad) is not None


def _raden_stammer_med_priset(rad: str, pris: int | None) -> bool:
    if pris is None:
        return BELOPP.search(rad) is None
    if pris == 0:
        return _resan_ingar(rad)
    return _kronor_inkl_moms(pris) in rad


def test_prismodellen_beskriver_klubbens_grundpaket_fr022(html_sidor: dict[str, str]) -> None:
    """Klubbens grundpaket är DJ och 4 timmars spelning, utan DJ-bänk (FR-059)."""
    grundpaket = _klubbens_regler()["grundpaket"]
    klubbens_del = _klubbens_del(html_sidor[PRIS_OCH_BOKA])

    assert _kronor_inkl_moms(grundpaket["pris"]) in klubbens_del
    assert re.search(rf"\b{grundpaket['ingaende_timmar']} timmar", klubbens_del)
    assert UI["prisrader"]["ingar_dj"] in klubbens_del
    assert UI["prisrader"]["ingar_djbank"] not in klubbens_del


def test_prismodellen_sager_att_inga_tillval_ingar_for_klubb_fr022(
    html_sidor: dict[str, str],
) -> None:
    klubbens_del = _klubbens_del(html_sidor[PRIS_OCH_BOKA])

    assert re.search(r"inga tillval", klubbens_del, re.IGNORECASE)
    namnda = [namn for namn in UI["tillvalsnamn"].values() if namn in klubbens_del]
    assert namnda == []


@pytest.mark.parametrize("zon", _klubbens_zoner(), ids=lambda zon: zon["id"])
def test_prismodellen_visar_klubbens_resa_per_zon_fr022(
    html_sidor: dict[str, str], zon: dict[str, Any]
) -> None:
    rader = _rader_om_orten(_klubbens_del(html_sidor[PRIS_OCH_BOKA]), zon["id"])

    assert any(_raden_stammer_med_priset(rad, zon.get("pris")) for rad in rader), rader


def test_den_allmanna_prismodellen_star_kvar_fore_klubbens_villkor(
    html_sidor: dict[str, str],
) -> None:
    allmanna = _allmanna_delen(html_sidor[PRIS_OCH_BOKA])

    assert _kronor_inkl_moms(PRISREGLER["grundpaket"]["pris"]) in allmanna
    assert UI["prisrader"]["ingar_djbank"] in allmanna
    assert _kronor_inkl_moms(PRISREGLER["timmar"]["pris_per_extra_timme"]) in allmanna
    assert len(_listrader(allmanna)) == len(PRISREGLER["zoner"])
