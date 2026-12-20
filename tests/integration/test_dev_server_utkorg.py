"""Den lokala servern skickar bekräftelserna till utkorgen (T078, US2-1, quickstart §3).

API-hanteraren anropas direkt, med minnesarkivet och utan nätverk. Datumet
bokningsvillkoren gäller från läses ur `bokningsvillkor.json` i den byggda katalogen (T244).
"""

import email
import email.policy
import json
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.foretaget import las_foretagsuppgifter
from djpiggvar.ingangar import dev_server, lambda_api
from djpiggvar.ingangar.sokvagar import projektrot

FORFRAGAN: dict[str, Any] = {
    "eventtyp": "privatfest",
    "datum": (date.today() + timedelta(days=60)).replace(day=15).isoformat(),
    "starttid": "20:00",
    "timmar": 3,
    "postnummer": "582 22",
    "tillval": [],
    "namn": "Testa Testsson",
    "epost": "testa@exempel.se",
    "telefon": "070-123 45 67",
    "kundtyp": "privat",
    "adress": "Storgatan 1, Linköping",
    "samtycke": True,
}
"""En giltig förfrågan från en privatperson (fiktiv testdata, T019). Priset är 4 000 kr."""


@pytest.fixture(autouse=True)
def ren_hanterare(monkeypatch: pytest.MonkeyPatch) -> None:
    """Minnesarkiv och minnesräknare, tomma för varje test."""
    monkeypatch.delenv(lambda_api.TABELL, raising=False)
    monkeypatch.delenv(lambda_api.URSPRUNG, raising=False)
    for varde in vars(lambda_api).values():
        if callable(getattr(varde, "cache_clear", None)):
            varde.cache_clear()


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    katalog = tmp_path / "dist"
    katalog.mkdir()
    (katalog / "bokningsvillkor.json").write_text(
        json.dumps({"galler_fran": "2026-11-02"}), encoding="utf-8"
    )
    return katalog


@pytest.fixture
def foretagets_epost(monkeypatch: pytest.MonkeyPatch) -> str:
    """DJ Piggvars adress, ur samma fil som mejlbyggaren läser (config/foretag.toml)."""
    fil = projektrot() / "config" / "foretag.toml"
    monkeypatch.setenv("DJPIGGVAR_FORETAG", str(fil))
    return las_foretagsuppgifter(fil).epost


@pytest.fixture
def utkorg(tmp_path: Path) -> Path:
    return tmp_path / "dist-dev" / "utkorg"


def _skicka_forfragan(dist: Path, utkorg: Path) -> int:
    """Anropar API-hanteraren som den lokala servern gör, utan nätverk."""
    handelse = {
        "version": "2.0",
        "rawPath": "/api/forfragan",
        "headers": {"content-type": "application/json", "accept": "application/json"},
        "requestContext": {
            "http": {"method": "POST", "path": "/api/forfragan", "sourceIp": "198.51.100.10"}
        },
        "body": json.dumps(FORFRAGAN),
        "isBase64Encoded": False,
    }
    svar = dev_server.skapa_api(dist, utkorg)(handelse, None)
    return int(svar["statusCode"])


def _mejlen(utkorg: Path) -> list[EmailMessage]:
    filer = sorted(utkorg.glob("*.eml"))
    policy = email.policy.default
    meddelanden = [email.message_from_bytes(f.read_bytes(), policy=policy) for f in filer]
    return [m for m in meddelanden if isinstance(m, EmailMessage)]


def _mottagarna(utkorg: Path) -> list[str]:
    """Adressen i To för varje mejl i utkorgen, sorterade."""
    return sorted(adress.addr_spec for mejl in _mejlen(utkorg) for adress in mejl["To"].addresses)


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_forfragan_ger_mejl_till_besokaren_och_dj_piggvar(
    dist: Path, utkorg: Path, foretagets_epost: str
) -> None:
    status = _skicka_forfragan(dist, utkorg)

    assert status == 201
    assert _mottagarna(utkorg) == sorted(["testa@exempel.se", foretagets_epost])


@pytest.mark.scenario("001", "us2_s1")
def test_us2_s1_bekraftelsen_har_villkorsdatumet_fran_den_byggda_filen(
    dist: Path, utkorg: Path
) -> None:
    _skicka_forfragan(dist, utkorg)

    besokarens = next(m for m in _mejlen(utkorg) if "testa@exempel.se" in str(m["To"]))
    text = besokarens.get_body(preferencelist=("plain",))
    assert text is not None
    assert "mån 2 nov 2026" in text.get_content()


def test_saknas_villkorsfilen_far_besokaren_kvitto_men_inga_mejl(dist: Path, utkorg: Path) -> None:
    (dist / "bokningsvillkor.json").unlink()

    status = _skicka_forfragan(dist, utkorg)

    assert status == 201
    assert _mejlen(utkorg) == []


def test_sandningsfel_i_utkorgen_loggas_och_besokaren_far_kvitto(
    dist: Path, tmp_path: Path, djpiggvar_loggposter: pytest.LogCaptureFixture
) -> None:
    fil_i_vagen = tmp_path / "ar-en-fil"
    fil_i_vagen.write_text("inte en katalog")

    status = _skicka_forfragan(dist, fil_i_vagen / "utkorg")

    assert status == 201
    handelser = [post.getMessage() for post in djpiggvar_loggposter.records]
    assert "mejl_sandningsfel" in handelser
