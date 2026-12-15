"""Läser data/postnummer.json och skapar värdeobjektet Kommunkoppling (data-model §2).

Filen skapas av scripts/bygg_postnummer.py:
`{"kalla": ..., "hamtad": "ÅÅÅÅ-MM-DD", "antal": N, "postnummer": {"58222": "0580", ...},
"kommuner": {"0580": "Linköping", ...}}`
"""

import json
from pathlib import Path

from djpiggvar.prissattning.doman.kommuner import Kommunkoppling


class JsonKommunKalla:
    """Porten KommunKalla. Läser filen en gång, när Lambdan startar."""

    def __init__(self, fil: Path) -> None:
        self._kommuner = las_kommunkoppling(fil)

    def kommunkoppling(self) -> Kommunkoppling:
        return self._kommuner


def las_kommunkoppling(fil: Path) -> Kommunkoppling:
    """Läser kommunkopplingen. Kastar ValueError om filen är trasig."""
    data = json.loads(fil.read_text(encoding="utf-8"))
    postnummer = data["postnummer"]
    if data["antal"] != len(postnummer):
        raise ValueError(
            f"{fil.name}: antal är {data['antal']} men filen har {len(postnummer)} postnummer."
        )
    return Kommunkoppling(postnummer, kommunnamn=data.get("kommuner", {}))
