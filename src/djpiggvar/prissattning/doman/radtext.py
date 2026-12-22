"""Det som texten för en rad i prisförslaget behöver: text-id:t och värdena att sätta in.

Texterna finns i språkfilen. Webbplatsen och mejlen sätter in värdena, så att raden blir
densamma på båda ställena.
"""

from dataclasses import dataclass

from djpiggvar.prissattning.doman.modeller import Prisrad
from djpiggvar.prissattning.doman.regler import EXTRA_TIMME_TEXT_ID, Prisregler


@dataclass(frozen=True)
class Radtext:
    """Text-id:t, antalet och timmarna som ingår i grundpaketet."""

    text_id: str
    antal: int
    timmar: int


def radtext_for(regler: Prisregler, rad: Prisrad) -> Radtext:
    """En extra timme har en egen text, "1 extra timme" (US1-15). Grundpaketets timmar är
    eventtypens, till exempel 4 för klubb (FR-060)."""
    text_id = EXTRA_TIMME_TEXT_ID if _ar_en_extra_timme(rad) else rad.text_id
    return Radtext(text_id=text_id, antal=rad.antal, timmar=regler.ingaende_timmar(rad.id))


def _ar_en_extra_timme(rad: Prisrad) -> bool:
    return rad.typ == "extra_timmar" and rad.antal == 1
