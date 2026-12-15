"""Den lokala servern skickar bekräftelserna till utkorgen (T078, US2-1, quickstart §3).

Servern körs på en ledig port med minnesarkivet, utan nätverk. Datumet bokningsvillkoren gäller
från läses ur `bokningsvillkor.json` i den byggda katalogen (T244).
"""

import email
import email.policy
import json
import urllib.request
from collections.abc import Iterator
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.ingangar import dev_server, lambda_api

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
def ren_hanterare(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Minnesarkiv och minnesräknare, tomma för varje test."""
    monkeypatch.delenv(lambda_api.TABELL, raising=False)
    monkeypatch.delenv(lambda_api.URSPRUNG, raising=False)
    for varde in vars(lambda_api).values():
        if callable(getattr(varde, "cache_clear", None)):
            varde.cache_clear()
    yield


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    katalog = tmp_path / "dist"
    katalog.mkdir()
    (katalog / "bokningsvillkor.json").write_text(
        json.dumps({"galler_fran": "2026-11-02"}), encoding="utf-8"
    )
    return katalog


@pytest.fixture
def utkorg(tmp_path: Path) -> Path:
    return tmp_path / "dist-dev" / "utkorg"


@pytest.fixture
def server_url(dist: Path, utkorg: Path) -> Iterator[str]:
    server = dev_server.starta_i_bakgrunden(dist, utkorg=utkorg)
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def _skicka_forfragan(server_url: str) -> int:
    begaran = urllib.request.Request(
        server_url + "/api/forfragan",
        data=json.dumps(FORFRAGAN).encode("utf-8"),
        headers={"content-type": "application/json", "accept": "application/json"},
    )
    with urllib.request.urlopen(begaran) as svar:
        status: int = svar.status
    return status


def _mejlen(utkorg: Path) -> list[EmailMessage]:
    filer = sorted(utkorg.glob("*.eml"))
    meddelanden = [email.message_from_bytes(f.read_bytes(), policy=email.policy.default) for f in filer]
    return [m for m in meddelanden if isinstance(m, EmailMessage)]


def test_us2_s1_forfragan_ger_tva_eml_filer_i_utkorgen(server_url: str, utkorg: Path) -> None:
    status = _skicka_forfragan(server_url)

    assert status == 201
    till = sorted(str(mejl["To"]) for mejl in _mejlen(utkorg))
    assert len(till) == 2
    assert any("testa@exempel.se" in adress for adress in till)


def test_us2_s1_bekraftelsen_har_villkorsdatumet_fran_den_byggda_filen(
    server_url: str, utkorg: Path
) -> None:
    _skicka_forfragan(server_url)

    besokarens = next(m for m in _mejlen(utkorg) if "testa@exempel.se" in str(m["To"]))
    text = besokarens.get_body(preferencelist=("plain",))
    assert text is not None
    assert "2 november 2026" in text.get_content()


def test_us2_s1_saknas_villkorsfilen_far_besokaren_kvitto_och_dj_far_sitt_mejl(
    server_url: str, utkorg: Path, dist: Path
) -> None:
    (dist / "bokningsvillkor.json").unlink()

    status = _skicka_forfragan(server_url)

    assert status == 201
    mejlen = _mejlen(utkorg)
    assert len(mejlen) == 1
    assert "testa@exempel.se" not in str(mejlen[0]["To"])
