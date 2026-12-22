"""Egenskaper som gäller för alla giltiga prisförfrågningar (Hypothesis, T037)."""

from collections.abc import Callable
from dataclasses import replace
from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from djpiggvar.prissattning.doman.berakna import berakna_prisforslag
from djpiggvar.prissattning.doman.eventtypsregler import Eventtypsregler
from djpiggvar.prissattning.doman.kommuner import Kommunkoppling
from djpiggvar.prissattning.doman.modeller import Prisforfragan, Prisforslag, Prisrad
from djpiggvar.prissattning.doman.regler import Prisregler

POSTNUMMER = ["58222", "60222", "43130", "41105", "11120", "99999"]
EVENTTYPER = ["brollop", "foretagsfest", "fodelsedag", "student", "klubb", "privatfest"]
FRISTAENDE_TILLVAL = ["toppar", "discoljus", "stroboskop", "mikrofon", "mixer", "silent_disco"]


@st.composite
def forfragningar(rita: st.DrawFn) -> Prisforfragan:
    tillval = set(rita(st.sets(st.sampled_from(FRISTAENDE_TILLVAL))))
    if "toppar" in tillval and rita(st.booleans()):
        tillval.add("baslada")
    return Prisforfragan(
        eventtyp=rita(st.sampled_from(EVENTTYPER)),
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


@given(forfragan=forfragningar(), annan_dag=forfragningar())
def test_datum_och_starttid_paverkar_inte_priset(
    regler: Prisregler,
    kommuner: Kommunkoppling,
    forfragan: Prisforfragan,
    annan_dag: Prisforfragan,
) -> None:
    """FR-006: samma eventtyp, timmar, postnummer och tillval ger samma prisförslag."""
    annan = replace(forfragan, datum=annan_dag.datum, starttid=annan_dag.starttid)
    rakna = _raknare(regler, kommuner)
    assert rakna(annan) == rakna(forfragan)


@given(data=st.data())
def test_eventtypen_paverkar_inte_priset_mellan_eventtyper_utan_egna_regler(
    regler: Prisregler, kommuner: Kommunkoppling, data: st.DataObject
) -> None:
    """FR-006: en eventtyp utan egna regler följer de gemensamma prisreglerna."""
    gemensamma = st.sampled_from(_eventtyper_utan_egna_regler(regler))
    forfragan = replace(data.draw(forfragningar()), eventtyp=data.draw(gemensamma))
    annan = replace(forfragan, eventtyp=data.draw(gemensamma))
    rakna = _raknare(regler, kommuner)
    assert rakna(annan) == rakna(forfragan)


@given(data=st.data())
def test_eventtyp_med_egna_regler_ger_de_gemensamma_priserna_for_sina_tillval(
    regler: Prisregler, kommuner: Kommunkoppling, data: st.DataObject
) -> None:
    """FR-006, FR-059: eventtypen tar bort de tillval den inte har, priserna är de gemensamma.

    Prisförslaget blir detsamma som för en eventtyp utan egna regler och utan de tillvalen,
    bortsett från grundpaketets radtext och `ignorerade_tillval`.
    """
    egna = data.draw(st.sampled_from(regler.eventtypsregler))
    forfragan = replace(data.draw(forfragningar()), eventtyp=egna.eventtyp)
    gemensam = data.draw(st.sampled_from(_eventtyper_utan_egna_regler(regler)))
    utan_tillval = replace(
        forfragan, eventtyp=gemensam, tillval=_tillval_som_finns(egna, forfragan.tillval)
    )
    rakna = _raknare(regler, kommuner)
    assert _utan_eventtypens_texter(rakna(forfragan)) == _utan_eventtypens_texter(
        rakna(utan_tillval)
    )


def _eventtyper_utan_egna_regler(regler: Prisregler) -> list[str]:
    med_egna = {egna.eventtyp for egna in regler.eventtypsregler}
    return [eventtyp for eventtyp in regler.eventtyper if eventtyp not in med_egna]


def _tillval_som_finns(egna: Eventtypsregler, tillval: frozenset[str]) -> frozenset[str]:
    """De valda tillvalen som finns för eventtypen. Saknas listan finns alla."""
    if egna.tillval is None:
        return tillval
    return tillval & frozenset(egna.tillval)


def _utan_eventtypens_texter(forslag: Prisforslag) -> Prisforslag:
    """Prisförslaget utan grundpaketets radtext och utan `ignorerade_tillval`."""
    rader = tuple(_utan_grundpaketets_text(rad) for rad in forslag.rader)
    return replace(forslag, rader=rader, ignorerade_tillval=())


def _utan_grundpaketets_text(rad: Prisrad) -> Prisrad:
    if rad.typ != "grundpaket":
        return rad
    return replace(rad, text_id="")
