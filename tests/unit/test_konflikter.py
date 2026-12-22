"""Skriptet som märker PR:er med konflikt mot main (research R33, T171)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import konflikter as skript

ETIKETT = skript.ETIKETT


def _pr(nummer: int, mergeable: str, etiketter: tuple[str, ...] = ()) -> skript.Pr:
    return skript.Pr(nummer=nummer, mergeable=mergeable, etiketter=frozenset(etiketter))


def test_konflikt_utan_etikett_far_etikett_och_kommentar() -> None:
    assert skript.atgard(_pr(1, "CONFLICTING")) == skript.Atgard.MARK


def test_konflikt_med_etikett_lamnas_ifred() -> None:
    assert skript.atgard(_pr(1, "CONFLICTING", (ETIKETT,))) == skript.Atgard.INGEN


def test_lost_konflikt_tar_bort_etiketten() -> None:
    assert skript.atgard(_pr(1, "MERGEABLE", (ETIKETT, "annan"))) == skript.Atgard.AVMARK


def test_utan_konflikt_och_etikett_gors_inget() -> None:
    assert skript.atgard(_pr(1, "MERGEABLE")) == skript.Atgard.INGEN


def test_okant_lage_vantar() -> None:
    assert skript.atgard(_pr(1, "UNKNOWN")) == skript.Atgard.INGEN
    assert skript.atgard(_pr(1, "UNKNOWN", (ETIKETT,))) == skript.Atgard.INGEN


def test_las_pr_tolkar_gh_json() -> None:
    data = '[{"number": 28, "mergeable": "CONFLICTING", "labels": [{"name": "konflikt"}]}]'
    assert skript.las_pr(data) == [_pr(28, "CONFLICTING", (ETIKETT,))]


def test_kommentaren_forklarar_varfor_ci_saknas() -> None:
    assert "kör inte" in skript.KOMMENTAR
    assert "git rebase origin/main" in skript.KOMMENTAR


def test_kommentaren_har_receptet_for_en_squash_mergad_bas() -> None:
    assert "git rebase --onto origin/main" in skript.KOMMENTAR


TASKS_FIL = "specs/001-webbplats/tasks.md"
ANNAN_TASKS_FIL = "specs/002-annat/tasks.md"

DIFF_MED_NYA_ID = f"""diff --git a/{TASKS_FIL} b/{TASKS_FIL}
--- a/{TASKS_FIL}
+++ b/{TASKS_FIL}
@@ -360,3 +360,5 @@
 - [X] T192 Oförändrad uppgift
+- [ ] T223 Ny uppgift
+- [ ] T224 Ny uppgift till
 - [ ] T010 Oförändrad uppgift
"""

DIFF_MED_ANDRAD_RAD = f"""diff --git a/{TASKS_FIL} b/{TASKS_FIL}
--- a/{TASKS_FIL}
+++ b/{TASKS_FIL}
@@ -360,3 +360,3 @@
 - [ ] T010 Oförändrad uppgift
-- [ ] T192 Gammal formulering
+- [ ] T192 Ny formulering
"""


def _pr_med_krock(mergeable: str, etiketter: tuple[str, ...] = ()) -> skript.Pr:
    return skript.Pr(
        nummer=1,
        mergeable=mergeable,
        etiketter=frozenset(etiketter),
        id_krockar=("T223", "T224"),
    )


def _tasks(*rader: str) -> str:
    """Texten i en `tasks.md` på `main` med raderna i den ordning de står."""
    return "".join(f"{rad}\n" for rad in rader)


ANNAN_SESSIONS_T223 = "- [ ] T223 En annan sessions uppgift"
ANNAN_SESSIONS_T224 = "- [ ] T224 En annan sessions uppgift till"


def test_krockande_id_ar_pr_ens_tillagda_id_som_finns_pa_main() -> None:
    pa_main = {
        TASKS_FIL: _tasks("- [X] T001 Första", "- [X] T192 Oförändrad uppgift", ANNAN_SESSIONS_T223)
    }
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == ["T223"]


def test_krockande_id_namns_i_nummerordning() -> None:
    pa_main = {TASKS_FIL: _tasks(ANNAN_SESSIONS_T224, ANNAN_SESSIONS_T223)}
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == ["T223", "T224"]


def test_nya_id_som_inte_finns_pa_main_krockar_inte() -> None:
    pa_main = {TASKS_FIL: _tasks("- [X] T001 Första", "- [X] T192 Oförändrad uppgift")}
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == []


def test_andrad_rad_for_en_befintlig_uppgift_ar_ingen_krock() -> None:
    pa_main = {TASKS_FIL: _tasks("- [ ] T010 Oförändrad uppgift", "- [ ] T192 Gammal formulering")}
    assert skript.krockande_id(DIFF_MED_ANDRAD_RAD, pa_main) == []


DIFF_I_ANNAN_SPEC = f"""diff --git a/{ANNAN_TASKS_FIL} b/{ANNAN_TASKS_FIL}
--- a/{ANNAN_TASKS_FIL}
+++ b/{ANNAN_TASKS_FIL}
@@ -10,1 +10,2 @@
 - [ ] T236 Oförändrad uppgift
+- [ ] T223 Ny uppgift i en annan spec
"""

DIFF_SOM_FLYTTAR_TILL_ANNAN_SPEC = f"""diff --git a/{TASKS_FIL} b/{TASKS_FIL}
--- a/{TASKS_FIL}
+++ b/{TASKS_FIL}
@@ -360,2 +360,1 @@
 - [X] T192 Oförändrad uppgift
-- [ ] T223 Gammal formulering
diff --git a/{ANNAN_TASKS_FIL} b/{ANNAN_TASKS_FIL}
--- a/{ANNAN_TASKS_FIL}
+++ b/{ANNAN_TASKS_FIL}
@@ -10,1 +10,2 @@
 - [ ] T236 Oförändrad uppgift
+- [ ] T223 Ny formulering
"""

ANNAN_SPEC_PA_MAIN = _tasks("- [ ] T236 Oförändrad uppgift")


@pytest.mark.scenario("002", "us3_s3")
def test_002_us3_s3_samma_id_i_en_annan_specs_tasks_ar_en_krock() -> None:
    """Uppgifts-id är unika i hela repot (research R37 punkt 4, T238)."""
    pa_main = {TASKS_FIL: _tasks(ANNAN_SESSIONS_T223), ANNAN_TASKS_FIL: ANNAN_SPEC_PA_MAIN}
    krockar = skript.krockande_id(DIFF_I_ANNAN_SPEC, pa_main)
    assert krockar == ["T223"]
    pr = skript.Pr(nummer=1, mergeable="MERGEABLE", etiketter=frozenset(), id_krockar=("T223",))
    assert skript.atgard(pr) == skript.Atgard.MARK
    assert "T223" in skript.kommentar(pr)


def test_rad_som_finns_ordagrant_i_en_annan_spec_pa_main_ar_ingen_krock() -> None:
    """Spec 002, edge case: R33 punkt 6 gäller oförändrat mellan specar."""
    pa_main = {
        TASKS_FIL: _tasks("- [X] T223 Ny uppgift i en annan spec"),
        ANNAN_TASKS_FIL: ANNAN_SPEC_PA_MAIN,
    }
    assert skript.krockande_id(DIFF_I_ANNAN_SPEC, pa_main) == []


def test_uppgift_som_flyttas_till_en_annan_spec_ar_ingen_krock() -> None:
    """Spec 002, edge case: en uppgift som formuleras om är ingen krock, också mellan specar."""
    pa_main = {
        TASKS_FIL: _tasks("- [X] T192 Oförändrad uppgift", "- [ ] T223 Gammal formulering"),
        ANNAN_TASKS_FIL: ANNAN_SPEC_PA_MAIN,
    }
    assert skript.krockande_id(DIFF_SOM_FLYTTAR_TILL_ANNAN_SPEC, pa_main) == []


def test_tillagd_rad_som_redan_finns_ordagrant_pa_main_ar_ingen_krock() -> None:
    """En staplad PR vars bas har squash-mergats har kvar basens rader i diffen (R33 punkt 6)."""
    pa_main = {TASKS_FIL: _tasks("- [ ] T223 Ny uppgift", "- [ ] T224 Ny uppgift till")}
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == []


def test_tillagd_rad_som_ar_avbockad_pa_main_med_samma_text_ar_ingen_krock() -> None:
    """*Bocka av* kan ha bockat av basens rader efter merge (R33 punkt 6)."""
    pa_main = {TASKS_FIL: _tasks("- [X] T223 Ny uppgift", "- [x] T224 Ny uppgift till")}
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == []


def test_tillagd_rad_med_samma_id_men_annan_text_pa_main_ar_en_krock() -> None:
    pa_main = {TASKS_FIL: _tasks("- [ ] T223 Ny uppgift", ANNAN_SESSIONS_T224)}
    assert skript.krockande_id(DIFF_MED_NYA_ID, pa_main) == ["T224"]


def test_pr_utan_angivna_id_krockar_har_inga() -> None:
    assert _pr(1, "MERGEABLE").id_krockar == ()


@pytest.mark.parametrize("mergeable", ["MERGEABLE", "CONFLICTING", "UNKNOWN"])
def test_id_krock_utan_etikett_far_etikett_och_kommentar(mergeable: str) -> None:
    assert skript.atgard(_pr_med_krock(mergeable)) == skript.Atgard.MARK


@pytest.mark.parametrize("mergeable", ["MERGEABLE", "CONFLICTING", "UNKNOWN"])
def test_id_krock_med_etikett_behaller_etiketten(mergeable: str) -> None:
    assert skript.atgard(_pr_med_krock(mergeable, (ETIKETT,))) == skript.Atgard.INGEN


def test_kommentaren_vid_id_krock_namnger_id_na() -> None:
    kommentar = skript.kommentar(_pr_med_krock("MERGEABLE"))
    assert "T223" in kommentar
    assert "T224" in kommentar


def test_kommentaren_vid_bara_textkonflikt_ar_den_vanliga() -> None:
    assert skript.kommentar(_pr(1, "CONFLICTING")) == skript.KOMMENTAR


def test_textkonflikt_och_id_krock_ger_en_enda_kommentar() -> None:
    kommentar = skript.kommentar(_pr_med_krock("CONFLICTING"))
    assert skript.KOMMENTAR in kommentar
    assert "T223, T224" in kommentar


def test_korning_for_en_pr_ror_bara_den_pr_en() -> None:
    pr_lista = [_pr(1, "CONFLICTING"), _pr(2, "MERGEABLE", (ETIKETT,))]
    assert skript.valj_pr(pr_lista, 2) == [pr_lista[1]]


def test_korning_efter_push_till_main_ror_alla_pr() -> None:
    pr_lista = [_pr(1, "CONFLICTING"), _pr(2, "MERGEABLE")]
    assert skript.valj_pr(pr_lista, None) == pr_lista


def test_tomt_nummer_betyder_alla_pr() -> None:
    assert skript.las_nummer([""]) is None
    assert skript.las_nummer([]) is None
    assert skript.las_nummer(["51"]) == 51


# --- Markören (T309, research R48 punkt 1, ägarens beslut 2026-12-21) -----------------------
# Kommentaren skrivs av github-actions[bot], som är betrodd bara för en kommentar som börjar
# med en känd markör. Utan markören agentgranskas en PR som har haft etiketten aldrig mer.


def test_kommentarens_markor_ar_en_dold_html_kommentar() -> None:
    assert skript.MARKOR == "<!-- djpiggvar-konflikt -->"


@pytest.mark.parametrize(
    "pr",
    [_pr(1, "CONFLICTING"), _pr_med_krock("MERGEABLE"), _pr_med_krock("CONFLICTING")],
    ids=["textkonflikt", "id-krock", "bada"],
)
def test_kommentaren_borjar_med_markoren(pr: skript.Pr) -> None:
    assert skript.kommentar(pr).startswith(skript.MARKOR), skript.kommentar(pr)


# --- Research-nummer som redan finns på main (T328, research R37 punkt 4) -----------------
# Ett beslut är en fil `specs/<spec>/research/R<nummer>-<namn>.md`. En PR som lägger till ett
# beslut med ett nummer som en annan fil på `main` har, i vilken spec som helst, får etiketten.
# En fil som redan finns på `main` med samma sökväg är ingen krock: en staplad PR vars bas har
# squash-mergats har kvar basens filer i sin diff.

RESEARCH_PA_MAIN = [
    "specs/002-arbetssatt/research/R47-snabbare-make-check.md",
    "specs/002-arbetssatt/research/R48-betrodd-text.md",
]


def _diff_med_nytt_beslut(fil: str) -> str:
    return "\n".join(
        [
            f"diff --git a/{fil} b/{fil}",
            "new file mode 100644",
            "--- /dev/null",
            f"+++ b/{fil}",
            "@@ -0,0 +1 @@",
            "+# Beslut",
            "",
        ]
    )


NYTT_BESLUT = [
    ("specs/002-arbetssatt/research/R47-annat-beslut.md", ["R47"]),
    ("specs/001-webbplats-pris-bokning/research/R48-prisbeslut.md", ["R48"]),
    ("specs/002-arbetssatt/research/R52-nytt-beslut.md", []),
    ("specs/002-arbetssatt/research/R47-snabbare-make-check.md", []),
]


@pytest.mark.parametrize(
    ("fil", "krockar"),
    NYTT_BESLUT,
    ids=["samma-spec", "annan-spec", "nytt-nummer", "samma-fil-som-pa-main"],
)
def test_krockande_researchnummer_ar_nya_beslut_vars_nummer_finns_pa_main(
    fil: str, krockar: list[str]
) -> None:
    diff = _diff_med_nytt_beslut(fil)

    assert skript.krockande_researchnummer(diff, RESEARCH_PA_MAIN) == krockar


def _pr_med_researchkrock(etiketter: tuple[str, ...] = ()) -> skript.Pr:
    return skript.Pr(
        nummer=1,
        mergeable="MERGEABLE",
        etiketter=frozenset(etiketter),
        research_krockar=("R47",),
    )


def test_researchkrock_utan_etikett_far_etikett_och_kommentar() -> None:
    assert skript.atgard(_pr_med_researchkrock()) == skript.Atgard.MARK


def test_researchkrock_med_etikett_behaller_etiketten() -> None:
    assert skript.atgard(_pr_med_researchkrock((ETIKETT,))) == skript.Atgard.INGEN


def test_kommentaren_vid_researchkrock_namnger_numret_och_kommandot() -> None:
    text = skript.kommentar(_pr_med_researchkrock())

    assert text.startswith(skript.MARKOR), text
    assert "R47" in text, text
    assert "scripts/uppgifter.py nasta-research" in text, text


# --- Ett omdöpt beslut (T334, agentgranskningen av #169) ----------------------------------
# En PR som byter namn på ett beslut tar bort den gamla filen (`--- a/…`) och lägger till den
# nya med samma nummer. Numret är då inte taget av något annat beslut, så det är ingen krock.

R48_PA_MAIN = "specs/002-arbetssatt/research/R48-betrodd-text.md"
R48_NYTT_NAMN = "specs/002-arbetssatt/research/R48-betrodd-text-i-hookar.md"


def _diff_som_tar_bort_beslut(fil: str) -> str:
    return "\n".join(
        [
            f"diff --git a/{fil} b/{fil}",
            "deleted file mode 100644",
            f"--- a/{fil}",
            "+++ /dev/null",
            "@@ -1 +0,0 @@",
            "-# Beslut",
            "",
        ]
    )


def _diff_som_byter_namn_med_andringar(gammal: str, ny: str) -> str:
    return "\n".join(
        [
            f"diff --git a/{gammal} b/{ny}",
            "similarity index 90%",
            f"rename from {gammal}",
            f"rename to {ny}",
            f"--- a/{gammal}",
            f"+++ b/{ny}",
            "@@ -1 +1 @@",
            "-# Beslut",
            "+# Beslut om betrodd text",
            "",
        ]
    )


OMDOPT_BESLUT = [
    _diff_som_tar_bort_beslut(R48_PA_MAIN) + _diff_med_nytt_beslut(R48_NYTT_NAMN),
    _diff_med_nytt_beslut(R48_NYTT_NAMN) + _diff_som_tar_bort_beslut(R48_PA_MAIN),
    _diff_som_byter_namn_med_andringar(R48_PA_MAIN, R48_NYTT_NAMN),
]


@pytest.mark.parametrize(
    "diff", OMDOPT_BESLUT, ids=["borttagen-forst", "tillagd-forst", "rename-i-git"]
)
def test_ett_omdopt_beslut_ar_ingen_researchkrock(diff: str) -> None:
    assert skript.krockande_researchnummer(diff, RESEARCH_PA_MAIN) == []


def test_nytt_beslut_med_nummer_pa_main_krockar_fast_ett_annat_beslut_tas_bort() -> None:
    diff = _diff_som_tar_bort_beslut(R48_PA_MAIN) + _diff_med_nytt_beslut(
        "specs/002-arbetssatt/research/R47-annat-beslut.md"
    )

    assert skript.krockande_researchnummer(diff, RESEARCH_PA_MAIN) == ["R47"]
