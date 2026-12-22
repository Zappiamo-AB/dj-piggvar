"""Strukturerad data (JSON-LD) för sidorna (research R12, contracts/sajt.md).

Skiva B har `FAQPage` på Vanliga frågor och `AboutPage` på Om oss. De andra typerna i T095
läggs till med sina sidor.
"""

import json
from dataclasses import dataclass
from typing import Any

from djpiggvar.innehall import Sida

SCHEMA_ORG = "https://schema.org"


@dataclass(frozen=True)
class FragaOchSvar:
    """En vanlig fråga med svaret färdigt att visa, med priserna ifyllda."""

    fraga: str
    svar: str


def faq_sida(fragor: list[FragaOchSvar], url: str) -> dict[str, Any]:
    """`FAQPage` med en `Question` per fråga."""
    return {
        "@context": SCHEMA_ORG,
        "@type": "FAQPage",
        "url": url,
        "mainEntity": [_fraga(fraga) for fraga in fragor],
    }


def om_oss_sida(sida: Sida, url: str) -> dict[str, Any]:
    """`AboutPage`. Listan av `Person` kommer med DJ:arna i US4."""
    return {
        "@context": SCHEMA_ORG,
        "@type": "AboutPage",
        "name": sida.rubrik.sv,
        "description": sida.beskrivning.sv,
        "url": url,
    }


def som_skript(data: dict[str, Any]) -> str:
    """JSON-texten för ett `<script type="application/ld+json">`-block. Tecknet `<` skrivs
    som `\\u003c`, så att en text i innehållet inte kan avsluta blocket."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def _fraga(fraga: FragaOchSvar) -> dict[str, Any]:
    return {
        "@type": "Question",
        "name": fraga.fraga,
        "acceptedAnswer": {"@type": "Answer", "text": fraga.svar},
    }
