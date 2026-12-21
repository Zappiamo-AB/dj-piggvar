"""Egenskaper som gäller för alla giltiga prisförfrågningar (Hypothesis, T037)."""

import dataclasses
from collections.abc import Callable
from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from djpiggvar.prissattning.doman.berakna import berakna_prisforslag
from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag
from djpiggvar.prissattning.doman.regler import Prisregler

POSTNUMMER = ["58222", "60222", "43130", "41105", "11120", "99999"]
EVENTTYPER = ("brollop", "foretagsfest", "fodelsedag", "student", "klubb", "privatfest")
EVENTTYPER_UTOM_KLUBB = tuple(eventtyp for eventtyp in EVENTTYPER if eventtyp != "klubb")
"""Eventtyperna som har samma priser. Klubb har egna regler (FR-006, FR-059)."""
FRISTAENDE_TILLVAL = ["toppar", "discoljus", "stroboskop", "mikrofon", "mixer", "silent_disco"]


@st.composite
def forfragningar(rita: st.DrawFn, eventtyper: tuple[str, ...] = EVENTTYPER) -> Prisforfragan:
    tillval = set(rita(st.sets(st.sampled_from(FRISTAENDE_TILLVAL))))
    if "toppar" in tillval and rita(st.booleans()):
        tillval.add("baslada")
    return Prisforfragan(
        eventtyp=rita(st.sampled_from(eventtyper)),
        datum=rita(st.dates(min_value=date(2027, 3, 1), max_value=date(2029, 2, 28))),
        starttid=rita(st.times()),
        timmar=rita(st.integers(min_value=3, max_value=12)),
        postnummer=rita(st.sampled_from(POSTNUMMER)),
        tillval=frozenset(tillval),
    )


def _raknare(
    regler: Prisregler, kommuner: Kommunkoppling
) -> Callable[[Prisforfragan], Prisforslag]:
    return lambda forfragan: berakna_prisforslag(regler, kommuner, forfragan)


@given(forfragan=forfragningar())
def test_raderna_summerar_till_totalen(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> None:
    forslag = _raknare(regler, kommuner)(forfragan)
    assert forslag.summa_exkl_moms == sum(r.belopp_exkl_moms or 0 for r in forslag.rader)
    assert forslag.summa_inkl_moms == sum(r.belopp_inkl_moms or 0 for r in forslag.rader)


@given(forfragan=forfragningar())
def test_momsen_ar_exakt_25_procent_av_summan_exklusive_moms(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> None:
    forslag = _raknare(regler, kommuner)(forfragan)
    assert forslag.moms * 100 == forslag.summa_exkl_moms * 25
    assert forslag.summa_inkl_moms == forslag.summa_exkl_moms + forslag.moms


@given(forfragan=forfragningar())
def test_ingen_summa_ar_negativ(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> None:
    forslag = _raknare(regler, kommuner)(forfragan)
    assert min(forslag.summa_exkl_moms, forslag.moms, forslag.summa_inkl_moms) >= 0
    assert all((rad.belopp_inkl_moms or 0) >= 0 for rad in forslag.rader)


@given(
    forfragan=forfragningar(EVENTTYPER_UTOM_KLUBB),
    annan_dag=forfragningar(EVENTTYPER_UTOM_KLUBB),
)
def test_eventtyp_datum_och_starttid_paverkar_inte_priset(
    regler: Prisregler,
    kommuner: Kommunkoppling,
    forfragan: Prisforfragan,
    annan_dag: Prisforfragan,
) -> None:
    """FR-006: samma timmar, postnummer och tillval ger samma prisförslag, utom för klubb."""
    annan = Prisforfragan(
        eventtyp=annan_dag.eventtyp,
        datum=annan_dag.datum,
        starttid=annan_dag.starttid,
        timmar=forfragan.timmar,
        postnummer=forfragan.postnummer,
        tillval=forfragan.tillval,
    )
    rakna = _raknare(regler, kommuner)
    assert rakna(annan) == rakna(forfragan)


@given(forfragan=forfragningar(("klubb",)))
def test_klubb_far_samma_pris_med_och_utan_tillval(
    regler: Prisregler, kommuner: Kommunkoppling, forfragan: Prisforfragan
) -> None:
    """FR-059: tillval som skickas för klubb räknas inte med."""
    utan_tillval = dataclasses.replace(forfragan, tillval=frozenset())
    rakna = _raknare(regler, kommuner)
    assert rakna(forfragan) == rakna(utan_tillval)
