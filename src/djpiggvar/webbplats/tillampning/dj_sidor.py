"""DJ-sidorna, `/dj/<slug>/` (US4-4, FR-034, FR-035, contracts/sajt.md).

En DJ-sida visar DJ-profilen med designsystemets DJProfile och har `ProfilePage` med DJ:n som
`Person` (research R12). Den visar aldrig pris, tillgänglighet eller en boka-knapp för DJ:n,
bara en allmän länk till Pris och boka. Kort presentation är sidans meta-beskrivning
(contracts/innehallsmodell.md).
"""

from djpiggvar.innehall import DjProfil
from djpiggvar.webbplats.tillampning.sidram import ByggdSida, Sidbyggare, Sidram
from djpiggvar.webbplats.tillampning.strukturerad_data import Objekt, Person, person

MALL = "sidor/dj.html.j2"


def sokvag(dj: DjProfil) -> str:
    return f"/dj/{dj.slug}/"


def rendera(byggare: Sidbyggare, dj: DjProfil) -> ByggdSida:
    ram = Sidram(
        sokvag=sokvag(dj),
        titel=byggare.sprak.text("dj.titel", namn=dj.namn),
        beskrivning=dj.kort_presentation.sv,
        rubrik=dj.namn,
        uppdaterad=dj.uppdaterad,
        sidtyp="ProfilePage",
        sidans_falt={"mainEntity": djns_person(byggare, dj)},
    )
    return byggare.rendera(MALL, ram, dj=dj)


def djns_person(byggare: Sidbyggare, dj: DjProfil) -> Objekt:
    """DJ:n som `Person`, på DJ-sidan och i listan på Om oss (research R12)."""
    uppgifter = Person(
        namn=dj.namn,
        beskrivning=dj.kort_presentation.sv,
        url=byggare.url(sokvag(dj)),
        genrer=dj.genrer,
        sociala_lankar=tuple(lank.url for lank in dj.sociala_lankar),
        bild=None if dj.foto is None else byggare.bildens_url(dj.foto),
    )
    return person(uppgifter, byggare.bas_url)
