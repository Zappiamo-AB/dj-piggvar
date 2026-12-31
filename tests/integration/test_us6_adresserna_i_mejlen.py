"""Adresserna i mejlen: från och till `boka@djpiggvar.se`, med länkar till sajten (US6-5, T429).

Avsändaren prövas också som SES får den, med namnet (T435, contracts/mejl.md avsnitt 1 och 2).

Mejlen byggs med mejl-Lambdans byggare, som läser config/foretag.toml. De andra mejltesterna
använder tests/data/foretag.toml och märker därför inte vilken adress produktionen har.
Adresserna står ordagrant här, som i specen.
"""

import re
from datetime import UTC, date, datetime, time
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest

from djpiggvar.forfragningar import (
    Bokningsforfragan,
    Eventuppgifter,
    Forfragningsuppgifter,
    Kontaktuppgifter,
    OmraknatPris,
    Referens,
)
from djpiggvar.ingangar.lambda_utskick import skapa_byggare
from djpiggvar.prissattning import (
    Kommunkoppling,
    Prisforfragan,
    berakna_prisforslag,
    las_prisregler,
)
from djpiggvar.utskick.adaptrar.jinja_mejl import JinjaMejl
from djpiggvar.utskick.adaptrar.ses import SesMejlSandare

PROJEKTROT = Path(__file__).resolve().parents[2]
MEJLADRESSEN = "boka@djpiggvar.se"
BESOKARENS_ADRESS = "testa@exempel.se"
SAJTENS_ADRESS = "https://djpiggvar.se/"
WEBBADRESS = re.compile(r"https?://[^\s\"'<>]+")


class FastVillkor:
    """Bokningsvillkorens datum som ett fast värde, utan nätverk."""

    def galler_fran(self) -> date:
        return date(2026, 12, 12)


class SesSomSparar:
    """SES-klienten som sparar parametrarna i det senaste anropet, utan nätverk."""

    def __init__(self) -> None:
        self.anrop: dict[str, Any] = {}

    def send_email(self, **parametrar: Any) -> dict[str, str]:
        self.anrop = parametrar
        return {"MessageId": "ses-1"}


def _anropet_till_ses(meddelande: EmailMessage) -> dict[str, Any]:
    """Parametrarna som SES får när mejlet skickas."""
    ses = SesSomSparar()
    SesMejlSandare(ses).skicka(meddelande)  # type: ignore[arg-type]
    return ses.anrop


@pytest.fixture
def mejl(monkeypatch: pytest.MonkeyPatch) -> JinjaMejl:
    """Produktionens byggare, utan variablerna som byter företagsuppgifter eller mottagare."""
    monkeypatch.delenv("DJPIGGVAR_FORETAG", raising=False)
    monkeypatch.delenv("DJPIGGVAR_DJ_MOTTAGARE", raising=False)
    return skapa_byggare(FastVillkor())


@pytest.fixture
def forfragan() -> Bokningsforfragan:
    """En mottagen förfrågan med priset räknat av Prissättning."""
    prisforfragan = Prisforfragan(
        eventtyp="brollop",
        datum=date(2027, 6, 14),
        starttid=time(20, 0),
        timmar=3,
        postnummer="58222",
        tillval=frozenset(),
    )
    uppgifter = Forfragningsuppgifter(
        kontakt=Kontaktuppgifter(
            namn="Testa Testsson",
            epost=BESOKARENS_ADRESS,
            telefon="070-123 45 67",
            kundtyp="privat",
        ),
        fakturering=None,
        event=Eventuppgifter.fran_prisforfragan(
            prisforfragan, adress="Storgatan 1, Linköping", antal_gaster=80, fritext=None
        ),
        samtycke=True,
    )
    regler = las_prisregler(PROJEKTROT / "config" / "prisregler.toml")
    kommuner = Kommunkoppling({"58222": "0580"}, kommunnamn={"0580": "Linköping"})
    forslag = berakna_prisforslag(regler, kommuner, prisforfragan)
    mottagen, _ = Bokningsforfragan.ta_emot(
        referens=Referens("DP-7K3M9Q"),
        skapad=datetime(2027, 3, 1, 12, 30, tzinfo=UTC),
        uppgifter=uppgifter,
        pris=OmraknatPris(
            prisforfragan=prisforfragan,
            prisforslag=forslag,
            gallande_prisversion=forslag.prisversion,
        ),
    )
    return mottagen


def _adressen(meddelande: EmailMessage, huvud: str) -> str:
    """Den enda mejladressen i ett huvud, utan namnet."""
    (adress,) = meddelande[huvud].addresses
    return str(adress.addr_spec)


def _webbadresserna(meddelande: EmailMessage) -> list[str]:
    """Varje webbadress i textdelen och HTML-delen."""
    delarna = [del_ for del_ in meddelande.walk() if del_.get_content_maintype() == "text"]
    return [adress for del_ in delarna for adress in WEBBADRESS.findall(del_.get_content())]


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_mejlet_till_dj_gar_fran_och_till_boka(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    meddelande = mejl.till_dj(forfragan)

    assert _adressen(meddelande, "From") == MEJLADRESSEN
    assert _adressen(meddelande, "To") == MEJLADRESSEN
    assert _adressen(meddelande, "Reply-To") == BESOKARENS_ADRESS


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_bekraftelsen_gar_fran_boka_och_svaret_dit(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    meddelande = mejl.till_besokare(forfragan)

    assert _adressen(meddelande, "From") == MEJLADRESSEN
    assert _adressen(meddelande, "To") == BESOKARENS_ADRESS
    assert _adressen(meddelande, "Reply-To") == MEJLADRESSEN


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_lankarna_i_mejlen_gar_till_djpiggvar_se(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    """DJ-mejlet har inga länkar i dag. Får det en länk ska den också gå till sajten."""
    i_bekraftelsen = _webbadresserna(mejl.till_besokare(forfragan))
    i_dj_mejlet = _webbadresserna(mejl.till_dj(forfragan))

    assert i_bekraftelsen, "hittade inga länkar i bekräftelsen"
    fel = [a for a in i_bekraftelsen + i_dj_mejlet if not a.startswith(SAJTENS_ADRESS)]
    assert fel == []


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_ses_far_dj_mejlets_avsandare_med_namnet(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    anrop = _anropet_till_ses(mejl.till_dj(forfragan))

    assert anrop["FromEmailAddress"] == "DJ Piggvar webbplats <boka@djpiggvar.se>"


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_ses_far_bekraftelsens_avsandare_med_namnet(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    anrop = _anropet_till_ses(mejl.till_besokare(forfragan))

    assert anrop["FromEmailAddress"] == "DJ Piggvar <boka@djpiggvar.se>"


@pytest.mark.scenario("001", "us6_s5")
def test_us6_s5_ses_far_mottagaren_och_mejlet_som_det_byggdes(
    mejl: JinjaMejl, forfragan: Bokningsforfragan
) -> None:
    meddelande = mejl.till_besokare(forfragan)

    anrop = _anropet_till_ses(meddelande)

    assert anrop["Destination"] == {"ToAddresses": [BESOKARENS_ADRESS]}
    assert anrop["Content"] == {"Raw": {"Data": meddelande.as_bytes()}}
