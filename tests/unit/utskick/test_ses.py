"""SES-adapterns sändningsfel i CloudWatch (T257, contracts/mejl.md, Leverans).

Ett fel från SES ger `SandningMisslyckades` med AWS felkod, så att loggen visar varför
mejlet inte gick iväg. Felmeddelandet följer inte med, eftersom det kan innehålla e-postadresser.
SES svarar med en botocore-stubbe, utan nätverk.
"""

from collections.abc import Iterator
from email.message import EmailMessage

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
