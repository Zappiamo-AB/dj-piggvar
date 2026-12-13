"""Inställningarna för ett steg: test eller produktion (research R29, T148).

Båda stegen byggs av samma stackar, i samma AWS-projekt och region. Teststeget har prefixet
DjPiggvarTest, en egen tabell, en egen adress och stänger ute sökmotorer.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Steg:
    prefix: str
    doman: str
    certifikat_arn: str | None
    tabellnamn: str
    testmiljo: bool
    lambda_paket: str


def steg_for_produktion(doman: str, certifikat_arn: str | None, lambda_paket: str) -> Steg:
    return Steg(
        prefix="DjPiggvar",
        doman=doman,
        certifikat_arn=certifikat_arn,
        tabellnamn="djpiggvar",
        testmiljo=False,
        lambda_paket=lambda_paket,
    )


def steg_for_test(doman: str, certifikat_arn: str | None, lambda_paket: str) -> Steg:
    return Steg(
        prefix="DjPiggvarTest",
        doman=doman,
        certifikat_arn=certifikat_arn,
        tabellnamn="djpiggvar-test",
        testmiljo=True,
        lambda_paket=lambda_paket,
    )
