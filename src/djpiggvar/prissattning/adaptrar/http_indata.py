"""Indata till ett prisförslag från HTTP, som JSON eller formulär (T048, data-model §3).

Pydantic kontrollerar att fälten finns och har rätt format. Reglerna som beror på
prisreglerna, kommunkopplingen och dagens datum kontrolleras i domänen (`kontroll.py`).
Båda ger samma fel: `OgiltigPrisforfragan` med ett text-id per fält.
"""

from collections.abc import Mapping
from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from djpiggvar.prissattning.doman.modeller import Faltfel, OgiltigPrisforfragan, Prisforfragan

FORMATFEL = {
    "eventtyp": "fel.eventtyp_okand",
    "datum": "fel.datum_ogiltigt",
    "starttid": "fel.starttid_ogiltig",
    "timmar": "fel.timmar_utanfor",
    "postnummer": "fel.postnummer_ogiltigt",
    "tillval": "fel.tillval_okant",
}
"""Fält till text-id, när fältet saknas eller har fel format."""

INDATA_FELTEXTER = frozenset(FORMATFEL.values())


class PrisforfraganIndata(BaseModel):
    """Fälten i `contracts/api.openapi.yaml` (Prisforfragan). Okända fält ignoreras."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True, frozen=True)

    eventtyp: str = Field(min_length=1)
    datum: date
    starttid: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    timmar: int
    postnummer: str = Field(min_length=1)
    tillval: list[str] = Field(default_factory=list)


def las_prisforfragan(data: Mapping[str, object]) -> Prisforfragan:
    """Prisförfrågan från JSON eller formulär. Kastar OgiltigPrisforfragan vid formatfel."""
    try:
        indata = PrisforfraganIndata.model_validate(data)
    except ValidationError as fel:
        raise OgiltigPrisforfragan(_faltfel(fel)) from fel
    return Prisforfragan(
        eventtyp=indata.eventtyp,
        datum=indata.datum,
        starttid=time.fromisoformat(indata.starttid),
        timmar=indata.timmar,
        postnummer=indata.postnummer,
        tillval=frozenset(indata.tillval),
    )


def _faltfel(fel: ValidationError) -> tuple[Faltfel, ...]:
    """Ett fel per fält, i fältens ordning."""
    felaktiga = {str(detalj["loc"][0]) for detalj in fel.errors() if detalj["loc"]}
    return tuple(Faltfel(falt, text_id) for falt, text_id in FORMATFEL.items() if falt in felaktiga)
