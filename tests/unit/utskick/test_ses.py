"""SES-adapterns sändningsfel i CloudWatch (T257) och avsändarens namn (T435, contracts/mejl.md).

Ett fel från SES ger `SandningMisslyckades` med AWS felkod, så att loggen visar varför
mejlet inte gick iväg. Felmeddelandet följer inte med, eftersom det kan innehålla e-postadresser.
SES svarar med en botocore-stubbe, utan nätverk.

Avsändarens namn kommer ur config/foretag.toml och kan ha å, ä eller ö. SES kräver då att
namnet är kodat enligt RFC 2047, eftersom avsändaren bara får ha ASCII-tecken.
"""

from collections.abc import Iterator
from email.header import decode_header, make_header
from email.headerregistry import Address
from email.message import EmailMessage
from typing import Any
from unittest.mock import Mock

import boto3
import pytest
from botocore.stub import Stubber

from djpiggvar.utskick.adaptrar.ses import SesMejlSandare
from djpiggvar.utskick.tillampning.portar import SandningMisslyckades

AVSANDARE = "djpiggvar@exempel.se"
MOTTAGARE = "testa@exempel.se"
SES_MEDDELANDE = (
    f"User is not authorized to perform ses:SendEmail on identity {AVSANDARE} for {MOTTAGARE}"
)


def _mejl() -> EmailMessage:
    meddelande = EmailMessage()
    meddelande["From"] = AVSANDARE
    meddelande["To"] = MOTTAGARE
    meddelande.set_content("hej")
    return meddelande


@pytest.fixture
def ses_som_nekar() -> Iterator[SesMejlSandare]:
    """SES-klienten svarar AccessDenied med ett meddelande som innehåller adresserna."""
    klient = boto3.client("sesv2", region_name="eu-north-1")
    with Stubber(klient) as stubbe:
        stubbe.add_client_error(
            "send_email",
            service_error_code="AccessDenied",
            service_message=SES_MEDDELANDE,
            http_status_code=403,
        )
        yield SesMejlSandare(klient)


def _orsaken(sandare: SesMejlSandare) -> str:
    with pytest.raises(SandningMisslyckades) as fel:
        sandare.skicka(_mejl())
    return str(fel.value)


def test_t257_sandningsfelet_har_aws_felkod(ses_som_nekar: SesMejlSandare) -> None:
    assert "AccessDenied" in _orsaken(ses_som_nekar)


@pytest.mark.parametrize("personuppgift", [AVSANDARE, MOTTAGARE, SES_MEDDELANDE])
def test_t257_sandningsfelet_har_inte_ses_meddelandet_eller_adresserna(
    ses_som_nekar: SesMejlSandare, personuppgift: str
) -> None:
    assert personuppgift not in _orsaken(ses_som_nekar)


def _avsandaren_hos_ses(namn: str) -> str:
    """Avsändaren som SES får för ett mejl från `namn`."""
    klient: Any = Mock()
    klient.send_email.return_value = {"MessageId": "ses-1"}
    meddelande = _mejl()
    meddelande.replace_header("From", Address(namn, addr_spec=AVSANDARE))
    SesMejlSandare(klient).skicka(meddelande)
    return str(klient.send_email.call_args.kwargs["FromEmailAddress"])


def test_t435_avsandarens_namn_med_svenska_tecken_nar_ses_kodat() -> None:
    avsandaren = _avsandaren_hos_ses("DJ Åke Näsström")

    assert avsandaren.isascii()
    assert str(make_header(decode_header(avsandaren))) == f"DJ Åke Näsström <{AVSANDARE}>"
