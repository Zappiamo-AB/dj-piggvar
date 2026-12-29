"""Inställningarna för ett steg: test eller produktion (research R29, T148).

Båda stegen byggs av samma stackar, i samma AWS-projekt och region. Teststeget har prefixet
DjPiggvarTest, en egen tabell, en egen adress och stänger ute sökmotorer. Teststegets mejl-Lambda
får bara skicka till SES-simulatorn och de tillåtna mottagarna (research R29, T189).
"""

from collections.abc import Sequence
from dataclasses import dataclass

# Larmämnet i DriftStack har ett fast namn, så att stegens stackar kan bygga ARN:et (T077).
LARMAMNE = "djpiggvar-larm"
# OIDC-rollen i DriftStack har ett fast namn, så att varje sajtstack kan ge den rätten i sin
# egen KeyValueStore utan att DriftStack importerar något från sajtstackarna (research R21).
DRIFTSATTNINGSROLL = "djpiggvar-github-driftsattning"
# Utfärdaren av GitHub Actions inloggning, som rollerna i DriftStack litar på (OIDC).
GITHUB_OIDC = "token.actions.githubusercontent.com"
SES_SIMULATORN = "*@simulator.amazonses.com"
# Teststegets DJ-mejl går till simulatorn, inte till DJ Piggvars grupp (T268, research R29).
DJ_MOTTAGARE_I_TEST = "success@simulator.amazonses.com"


@dataclass(frozen=True)
class Steg:
    prefix: str
    doman: str
    certifikat_arn: str | None
    tabellnamn: str
    testmiljo: bool
    lambda_paket: str
    # None: ingen begränsning av mottagare (produktionen).
    mejlmottagare: tuple[str, ...] | None
    # None: DJ-mejlet går till företagets adress (produktionen).
    dj_mottagare: str | None


def steg_for_produktion(doman: str, certifikat_arn: str | None, lambda_paket: str) -> Steg:
    return Steg(
        prefix="DjPiggvar",
        doman=doman,
        certifikat_arn=certifikat_arn,
        tabellnamn="djpiggvar",
        testmiljo=False,
        lambda_paket=lambda_paket,
        mejlmottagare=None,
        dj_mottagare=None,
    )


def steg_for_test(
    doman: str,
    certifikat_arn: str | None,
    lambda_paket: str,
    tillatna_mottagare: Sequence[str],
) -> Steg:
    return Steg(
        prefix="DjPiggvarTest",
        doman=doman,
        certifikat_arn=certifikat_arn,
        tabellnamn="djpiggvar-test",
        testmiljo=True,
        lambda_paket=lambda_paket,
        mejlmottagare=(SES_SIMULATORN, *tillatna_mottagare),
        dj_mottagare=DJ_MOTTAGARE_I_TEST,
    )
