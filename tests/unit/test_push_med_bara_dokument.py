"""En push med bara dokument kör bara kontrollerna för dokument (T466, spec 002 US1 scenario
11–14, FR-029, research R66 punkt 3).

Testerna pushar riktiga commits till en PR i ett låtsat GitHub (`dokumentpushar.py`) och ser vilka
kontroller som kördes, vilken commit sammanfattningen säger att resultatet bygger på och var måtten
och granskningsunderlaget kommer från. De säger inte vilket jobb, steg eller skript som avgör det.

Många tester börjar i samma läge: PR:ens första push ändrade en mall, och alla kontroller kördes
och blev gröna. Den commiten kallas den gröna commiten.
"""

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

from dokumentpushar import (  # noqa: E402
    ALLT,
    ALLT_UTOM_SAJTEN,
    AVBRUTEN,
    ETT_DOKUMENT,
    GAR_INTE_ATT_HAMTA,
    KRAVDA,
    MALLEN,
    PAGAR,
    ROD,
    SAKNAS,
    UTGANGEN,
    Korningen,
    Pushar,
    efter_den_forsta_pushen,
)
from prhandelser import SKARMBILDER  # noqa: E402

EN_ANNAN_FIL = "src/djpiggvar/prissattning/doman/pris.py"
ETT_ANNAT_DOKUMENT = "specs/002-arbetssatt/tasks.md"
INFRA = "infra/app.py"

DOKUMENT = [
    "docs/drift.md",
    "docs/doman/ordlista.md",
    "specs/002-arbetssatt/research/R66-ci-kor-mindre.md",
    "specs/001-webbplats-pris-bokning/contracts/sajt.md",
    "CLAUDE.md",
]
INTE_DOKUMENT = [
    EN_ANNAN_FIL,
    "specs/001-webbplats-pris-bokning/contracts/prisregler.schema.json",
    "docs/matt/historik.json",
    ".claude/skills/granska-pr/SKILL.md",
    ".github/dependabot.yml",
    "config/prisregler.toml",
    ".specify/memory/constitution.md",
    "README.md",
    "cms/CLAUDE.md",
    "content/specs/sida.md",
]

MATTEN, UNDERLAGET = "matt", "granskning-efter"

# Den första pushen, i ett utkast eller i en PR som är klar.
Laget = tuple[Pushar, Korningen]


@pytest.fixture
def utkastet(tmp_path: Path) -> Laget:
    return efter_den_forsta_pushen(tmp_path)


@pytest.fixture
def den_klara(tmp_path: Path) -> Laget:
    return efter_den_forsta_pushen(tmp_path, utkast=False)


def test_den_forsta_pushen_i_testerna_kor_allt_och_ar_gron(utkastet: Laget) -> None:
    """Läget som testerna börjar i, så att de inte blir gröna av att inget kördes."""
    _, gron = utkastet

    assert gron.korde(ALLT), gron
    assert gron.matten_fran == gron.id


# --- Scenario 11: bara dokument ---------------------------------------------------------


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_bara_kontrollerna_for_dokument_kors(utkastet: Laget) -> None:
    """De krävda jobben är gröna, inte överhoppade, och säger vilken commit de bygger på."""
    pr, gron = utkastet

    pushen = pr.push(*DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.bygger_pa(gron)


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_flera_pushar_i_rad_bygger_pa_samma_grona_commit(utkastet: Laget) -> None:
    pr, gron = utkastet
    den_forsta = pr.push(ETT_DOKUMENT)

    den_andra = pr.push(ETT_ANNAT_DOKUMENT)

    assert den_andra.korde_bara_dokumenten(), den_andra
    assert den_andra.bygger_pa(gron)
    assert not den_andra.bygger_pa(den_forsta)


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_den_senaste_grona_commiten_valjs(utkastet: Laget) -> None:
    pr, den_forsta = utkastet
    den_senaste = pr.push(EN_ANNAN_FIL)

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.bygger_pa(den_senaste)
    assert not pushen.bygger_pa(den_forsta)


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_flera_commits_i_en_push_raknas_tillsammans(utkastet: Laget) -> None:
    pr, gron = utkastet
    pr.andra(ETT_DOKUMENT)

    pushen = pr.push(ETT_ANNAT_DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.bygger_pa(gron)


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_ett_flyttat_och_ett_borttaget_dokument_ar_dokument(utkastet: Laget) -> None:
    pr, _ = utkastet
    pr.flytta(ETT_DOKUMENT, "docs/arkiv/drift.md")
    pr.ta_bort(ETT_ANNAT_DOKUMENT)

    assert pr.pusha().korde_bara_dokumenten()


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_main_far_ga_vidare_utan_att_grenen_uppdateras(utkastet: Laget) -> None:
    """Research R66 punkt 3.7: grenskyddet kräver inte heller att grenen är uppdaterad."""
    pr, gron = utkastet
    pr.main_gar_vidare(EN_ANNAN_FIL)

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.bygger_pa(gron)


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_en_pr_som_inte_andrar_sajten_far_bara_dokumentkontrollerna(
    tmp_path: Path,
) -> None:
    """CI hoppade över bygget och end-to-end (T191), men allt som skulle köras kördes."""
    pr, gron = efter_den_forsta_pushen(tmp_path, INFRA)

    pushen = pr.push(ETT_DOKUMENT)

    assert gron.korde(ALLT_UTOM_SAJTEN)
    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.matten_fran == gron.id


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_ett_fel_i_dokumenten_ger_ett_rott_kravt_jobb(utkastet: Laget) -> None:
    """Ett överhoppat jobb räknas som godkänt av grenskyddet, så ett krävt jobb ska fallera."""
    pr, _ = utkastet
    pr.lat_fallera("make check-dok")

    pushen = pr.push(ETT_DOKUMENT)

    assert "failure" in pushen.kravda.values(), pushen


@pytest.mark.scenario("002", "us1_s11")
def test_002_us1_s11_rattelsen_av_ett_dokument_bygger_pa_samma_grona_commit(
    utkastet: Laget,
) -> None:
    pr, gron = utkastet
    pr.lat_fallera("make check-dok")
    pr.push(ETT_DOKUMENT)
    pr.lat_fallera("")

    rattelsen = pr.push(ETT_DOKUMENT)

    assert rattelsen.korde_bara_dokumenten(), rattelsen
    assert rattelsen.bygger_pa(gron)


# --- Scenario 12: något annat än dokument -----------------------------------------------


@pytest.mark.scenario("002", "us1_s12")
@pytest.mark.parametrize("filen", INTE_DOKUMENT)
def test_002_us1_s12_allt_kors_nar_ocksa_nagot_annat_andras(utkastet: Laget, filen: str) -> None:
    pr, _ = utkastet

    pushen = pr.push(ETT_DOKUMENT, filen)

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id


@pytest.mark.scenario("002", "us1_s12")
def test_002_us1_s12_allt_kors_nar_koden_andras_efter_ett_dokument(utkastet: Laget) -> None:
    pr, _ = utkastet
    pr.push(ETT_DOKUMENT)

    assert pr.push(EN_ANNAN_FIL).korde(ALLT)


@pytest.mark.scenario("002", "us1_s12")
@pytest.mark.parametrize(
    ("fran", "till"),
    [(MALLEN, "docs/mallen.md"), (ETT_DOKUMENT, "content/drift.md")],
    ids=["till docs", "från docs"],
)
def test_002_us1_s12_en_flyttad_fil_raknas_med_bada_namnen(
    utkastet: Laget, fran: str, till: str
) -> None:
    pr, _ = utkastet
    pr.flytta(fran, till)

    assert pr.pusha().korde(ALLT)


@pytest.mark.scenario("002", "us1_s12")
@pytest.mark.parametrize("laget", [ROD, AVBRUTEN, PAGAR])
def test_002_us1_s12_kod_som_inte_har_blivit_gron_raknas_i_nasta_push(
    utkastet: Laget, laget: str
) -> None:
    """Den förra pushen ändrade kod, och den senaste gröna commiten är före den."""
    pr, _ = utkastet
    koden = pr.push(EN_ANNAN_FIL)
    pr.satt_laget(koden, laget)

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id


@pytest.mark.scenario("002", "us1_s12")
def test_002_us1_s12_dokumentpushen_som_korde_allt_blir_den_grona_commiten(
    utkastet: Laget,
) -> None:
    pr, _ = utkastet
    pr.satt_laget(pr.push(EN_ANNAN_FIL), ROD)
    den_nya_grona = pr.push(ETT_DOKUMENT)

    pushen = pr.push(ETT_DOKUMENT)

    assert den_nya_grona.korde(ALLT), den_nya_grona
    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.bygger_pa(den_nya_grona)


# --- Scenario 13: ingen säker grön commit -----------------------------------------------


@pytest.mark.scenario("002", "us1_s13")
@pytest.mark.parametrize("jobbet", KRAVDA)
def test_002_us1_s13_allt_kors_nar_ett_kravt_jobb_var_rott(utkastet: Laget, jobbet: str) -> None:
    pr, den_forsta = utkastet
    pr.satt_laget(den_forsta, ROD, jobbet)

    assert pr.push(ETT_DOKUMENT).korde(ALLT)


@pytest.mark.scenario("002", "us1_s13")
@pytest.mark.parametrize("laget", [AVBRUTEN, PAGAR])
def test_002_us1_s13_allt_kors_nar_den_enda_korningen_inte_blev_klar(
    utkastet: Laget, laget: str
) -> None:
    pr, den_forsta = utkastet
    pr.satt_laget(den_forsta, laget)

    assert pr.push(ETT_DOKUMENT).korde(ALLT)


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_en_pr_med_bara_dokument_kor_allt_forsta_gangen(tmp_path: Path) -> None:
    """Research R66 punkt 3.7. En grön körning på `main` är inte en commit i PR:en."""
    pr = Pushar(tmp_path)
    pr.kor_ci_pa_main()

    den_forsta = pr.push(ETT_DOKUMENT, action="opened")
    den_andra = pr.push(ETT_DOKUMENT)

    assert den_forsta.korde(ALLT_UTOM_SAJTEN), den_forsta
    assert den_andra.korde_bara_dokumenten(), den_andra
    assert den_andra.bygger_pa(den_forsta)


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_allt_kors_nar_grenen_har_skrivits_om(utkastet: Laget) -> None:
    """Filerna är desamma som i den gröna commiten, men den ligger inte i grenens historik."""
    pr, _ = utkastet
    pr.skriv_om_grenen()

    assert pr.push(ETT_DOKUMENT).korde(ALLT)


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_allt_kors_nar_main_har_tagits_in(utkastet: Laget) -> None:
    """Också när `main` bara ändrade dokument, och när en vanlig commit kommer efter."""
    pr, _ = utkastet
    pr.main_gar_vidare(ETT_ANNAT_DOKUMENT)
    pr.ta_in_main()

    assert pr.push(ETT_DOKUMENT).korde(ALLT)


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_allt_kors_nar_github_inte_svarar(utkastet: Laget) -> None:
    pr, _ = utkastet
    pr.svaren_fran_github_uteblir()

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde(ALLT), pushen


@pytest.mark.scenario("002", "us1_s13")
@pytest.mark.parametrize("hur", [SAKNAS, UTGANGEN, GAR_INTE_ATT_HAMTA])
def test_002_us1_s13_allt_kors_nar_matten_inte_gar_att_hamta(utkastet: Laget, hur: str) -> None:
    pr, gron = utkastet
    pr.forstor_artefakten(gron, MATTEN, hur)

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_allt_kors_nar_underlaget_finns_men_inte_gar_att_hamta(
    utkastet: Laget,
) -> None:
    """Research R66 punkt 3.13. Underlaget och måtten kommer då från den nya körningen."""
    pr, gron = utkastet
    pr.forstor_artefakten(gron, UNDERLAGET, GAR_INTE_ATT_HAMTA)

    pushen = pr.push(ETT_DOKUMENT)
    pr.markera_som_klar()

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id
    assert pr.underlaget_kommer_fran() == {pushen.id}


@pytest.mark.scenario("002", "us1_s13")
@pytest.mark.parametrize("artefakten", [MATTEN, UNDERLAGET])
def test_002_us1_s13_allt_kors_nar_en_artefakt_inte_gar_att_spara_om(
    utkastet: Laget, artefakten: str
) -> None:
    """Det som redan har sparats om får inte hindra jobben från att spara sitt eget."""
    pr, _ = utkastet
    pr.lat_nasta_uppladdning_fallera(artefakten)

    pushen = pr.push(ETT_DOKUMENT)
    pr.markera_som_klar()

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id
    assert pr.underlaget_kommer_fran() == {pushen.id}


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_samma_commit_en_gang_till_kor_allt(utkastet: Laget) -> None:
    """FR-029: inget dokument har ändrats sedan den gröna commiten, så det är ett annat fall."""
    pr, _ = utkastet

    assert pr.pusha(action="reopened").korde(ALLT)


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_en_omstartad_korning_kor_allt(utkastet: Laget) -> None:
    """*Re-run all jobs* på en körning som bara körde kontrollerna för dokument."""
    pr, _ = utkastet
    dokumentpushen = pr.push(ETT_DOKUMENT)

    omstarten = pr.kor_om_den_senaste()

    assert dokumentpushen.korde_bara_dokumenten(), dokumentpushen
    assert omstarten.korde(ALLT), omstarten
    assert omstarten.matten_fran == omstarten.id


@pytest.mark.scenario("002", "us1_s13")
@pytest.mark.parametrize("kontrollen", ["uv run ruff", "npx --no-install cdk synth"])
def test_002_us1_s13_allt_kors_efter_en_senare_rod_korning_av_allt(
    utkastet: Laget, kontrollen: str
) -> None:
    """Research R66 punkt 3.11. ruff är den första kontrollen, så stegen efter den hoppas över."""
    pr, _ = utkastet
    pr.push(ETT_DOKUMENT)
    pr.lat_fallera(kontrollen)
    omstarten = pr.kor_om_den_senaste()
    pr.lat_fallera("")

    pushen = pr.push(ETT_DOKUMENT)

    assert "failure" in omstarten.kravda.values(), omstarten
    assert pushen.korde(ALLT), pushen


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_allt_kors_nar_jobbet_som_avgor_det_fallerar(utkastet: Laget) -> None:
    """Research R66 punkt 3.12."""
    pr, _ = utkastet
    pr.ge_beslutsjobbet("failure")

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde(ALLT), pushen


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_ett_kravt_jobb_ar_rott_nar_korningen_avbryts_fore_beslutet(
    utkastet: Laget,
) -> None:
    """Research R66 punkt 3.12. Grenskyddet räknar överhoppade jobb som godkända."""
    pr, _ = utkastet
    pr.ge_beslutsjobbet("cancelled")

    pushen = pr.push(ETT_DOKUMENT)

    assert {"failure", "cancelled"} & set(pushen.kravda.values()), pushen


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_pa_main_kors_alltid_allt(tmp_path: Path) -> None:
    pr = Pushar(tmp_path)
    pr.kor_ci_pa_main()

    pushen = pr.push_till_main(ETT_DOKUMENT)

    assert pushen.korde(ALLT), pushen
    assert pushen.matten_fran == pushen.id


# --- Scenario 14: måtten ----------------------------------------------------------------


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_matten_kommer_fran_den_grona_commiten(utkastet: Laget) -> None:
    """*Bocka av* hämtar artefakten `matt` från körningen för PR:ens sista commit."""
    pr, gron = utkastet

    assert pr.push(ETT_DOKUMENT).matten_fran == gron.id
    assert pr.push(ETT_DOKUMENT).matten_fran == gron.id


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_kommentaren_lankar_till_korningen_som_matten_raknades_i(
    utkastet: Laget,
) -> None:
    """Research R66 punkt 3.14: rapporterna står i den gröna commitens körning."""
    pr, gron = utkastet

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.kommentaren_med_matten_lankar_till() == {gron.id}


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_kommentaren_lankar_till_den_egna_korningen_nar_allt_kors(
    utkastet: Laget,
) -> None:
    pr, _ = utkastet

    pushen = pr.push(EN_ANNAN_FIL)

    assert pr.kommentaren_med_matten_lankar_till() == {pushen.id}


# --- Scenario 14: granskningsunderlaget -------------------------------------------------

NAR_UNDERLAGET_BEGARS = pytest.mark.parametrize(
    "begar_underlaget",
    [Pushar.markera_som_klar, Pushar.satt_etiketten],
    ids=["markerad som klar", "etiketten"],
)


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_en_klar_pr_behaller_underlaget(den_klara: Laget) -> None:
    """Inga nya skärmbilder tas, eftersom PR:en redan har underlaget."""
    pr, gron = den_klara
    assert pr.underlaget_kommer_fran() == {gron.id}

    pushen = pr.push(ETT_DOKUMENT, utkast=False)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.underlaget_kommer_fran() == {gron.id}


@pytest.mark.scenario("002", "us1_s14")
@pytest.mark.parametrize("artefakten", [MATTEN, UNDERLAGET])
def test_002_us1_s14_en_klar_pr_far_nytt_underlag_nar_allt_kors(
    den_klara: Laget, artefakten: str
) -> None:
    """Underlaget från den gröna commiten är publicerat, men körningen bygger inte på den."""
    pr, gron = den_klara
    pr.forstor_artefakten(gron, artefakten, GAR_INTE_ATT_HAMTA)

    pushen = pr.push(ETT_DOKUMENT, utkast=False)

    assert pushen.korde(ALLT), pushen
    assert pr.underlaget_kommer_fran() == {pushen.id}


@pytest.mark.scenario("002", "us1_s14")
@pytest.mark.parametrize("hur", [SAKNAS, UTGANGEN])
def test_002_us1_s14_dokumentkontrollerna_racker_nar_underlaget_inte_finns_kvar(
    utkastet: Laget, hur: str
) -> None:
    """Research R66 punkt 3.13. Artefakten sparas i 14 dagar."""
    pr, gron = utkastet
    pr.forstor_artefakten(gron, UNDERLAGET, hur)

    pushen = pr.push(ETT_DOKUMENT)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pushen.matten_fran == gron.id


@pytest.mark.scenario("002", "us1_s14")
@NAR_UNDERLAGET_BEGARS
@pytest.mark.parametrize("antal_pushar", [1, 2])
def test_002_us1_s14_utkastet_far_underlaget_fran_den_grona_commiten(
    utkastet: Laget, begar_underlaget: Callable[[Pushar], None], antal_pushar: int
) -> None:
    pr, gron = utkastet
    pushar = [pr.push(ETT_DOKUMENT) for _ in range(antal_pushar)]

    begar_underlaget(pr)

    assert all(pushen.korde_bara_dokumenten() for pushen in pushar), pushar
    assert pr.underlaget_kommer_fran() == {gron.id}


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_publiceringen_vantar_pa_dokumentkorningen_som_pagar(utkastet: Laget) -> None:
    pr, gron = utkastet
    pushen = pr.push(ETT_DOKUMENT)
    pr.andra_sajtjobbet(klar_efter=3)

    pr.markera_som_klar()

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.underlaget_kommer_fran() == {gron.id}


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_underlaget_kommer_fran_den_senaste_grona_commiten(utkastet: Laget) -> None:
    pr, _ = utkastet
    den_senaste = pr.push(EN_ANNAN_FIL)
    pushen = pr.push(ETT_DOKUMENT)

    pr.markera_som_klar()

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.underlaget_kommer_fran() == {den_senaste.id}


@pytest.mark.scenario("002", "us1_s14")
@pytest.mark.parametrize(
    "pr_en",
    [{"utkast": False}, {"etiketter": (SKARMBILDER,)}],
    ids=["klar", "utkast med etiketten"],
)
def test_002_us1_s14_en_pr_utan_underlaget_far_det_vid_dokumentpushen(
    utkastet: Laget, pr_en: dict[str, Any]
) -> None:
    """Pushen kom innan underlaget hann publiceras för den gröna commiten."""
    pr, gron = utkastet

    pushen = pr.push(ETT_DOKUMENT, **pr_en)

    assert pushen.bygger_pa(gron)
    assert "end-to-end" not in pushen.kontrollerna
    assert pr.underlaget_kommer_fran() == {gron.id}
    assert pr.etiketterna() == []


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_en_rod_dokumentpush_lanar_inte_ett_aldre_underlag(utkastet: Laget) -> None:
    """Koden efter den gröna commiten är röd, så dokumentpushen kör allt och blir också röd."""
    pr, _ = utkastet
    pr.end_to_end_fallerar()
    pr.push(EN_ANNAN_FIL)
    pr.push(ETT_DOKUMENT)

    pr.markera_som_klar()

    assert pr.publicerade_filer() == {}


@pytest.mark.scenario("002", "us1_s10")
def test_002_us1_s10_inget_publiceras_nar_underlaget_har_forsvunnit(utkastet: Laget) -> None:
    pr, gron = utkastet
    pushen = pr.push(ETT_DOKUMENT)
    for korningen in (gron, pushen):
        pr.forstor_artefakten(korningen, UNDERLAGET, SAKNAS)

    pr.markera_som_klar()

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.publicerade_filer() == {}


@pytest.mark.scenario("002", "us1_s14")
def test_002_us1_s14_en_pr_som_inte_andrar_sajten_far_inget_underlag(tmp_path: Path) -> None:
    pr, _ = efter_den_forsta_pushen(tmp_path, INFRA, utkast=False)

    pushen = pr.push(ETT_DOKUMENT, utkast=False)

    assert pushen.korde_bara_dokumenten(), pushen
    assert pr.publicerade_filer() == {}
