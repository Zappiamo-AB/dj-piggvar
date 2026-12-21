"""Kontrollerna och skrivningen i `scripts/agentstart.py`, prövade i samma process (T210,
research R34, *Prov i sandlådan* och *En egen katalog per session, och starten skriver aldrig
där en session kan skriva*).

Testerna importerar skriptet, så att täckningen mäts. Hela starten genom `agent/start.sh`
prövas i `test_agentstart.py`, och skrivningen av en ny fil i `test_agentstart_skript.py`.

Varje test har en egen hemkatalog i `tmp_path`, en falsk `nono` först i PATH och ett litet
repo med en worktree. Git läser bara hemkatalogens `.gitconfig`.
"""

import json
import runpy
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentstart as skript

ROT = Path(__file__).resolve().parents[2]
SKRIPTET = ROT / "scripts" / "agentstart.py"

LAGSTA = "0.84.0"
INSTALLNINGAR = (
    "DJPIGGVAR_AGENT_NYCKEL=op://agent/nyckel\nDJPIGGVAR_CLAUDE_TOKEN=op://agent/claude\n"
)
UNDERMODULENS_OBJEKT = "0123456789abcdef0123456789abcdef01234567"

FALSK_NONO = """#!/bin/sh
echo "${FALSK_NONO_UTDATA}"
exit "${FALSK_NONO_KOD}"
"""

GIT_MILJO = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


@dataclass(frozen=True)
class Hemmet:
    """Hemkatalogen och katalogen med den falska `nono`."""

    hem: Path
    bin: Path

    @property
    def platser(self) -> skript.Platser:
        return skript.Platser.fran_hemmet(self.hem)


def _git(katalog: Path, *argument: str) -> str:
    resultat = subprocess.run(
        ["git", *argument], cwd=katalog, check=True, capture_output=True, text=True
    )
    return resultat.stdout.strip()


def _skapa_falsk_nono(bin_: Path) -> None:
    bin_.mkdir()
    nono = bin_ / "nono"
    nono.write_text(FALSK_NONO, encoding="utf-8")
    nono.chmod(0o755)


def _satt_miljon(monkeypatch: pytest.MonkeyPatch, hemmet: Hemmet) -> None:
    monkeypatch.setenv("HOME", str(hemmet.hem))
    monkeypatch.setenv("PATH", f"{hemmet.bin}:/usr/bin:/bin")
    monkeypatch.delenv("GIT_CONFIG_GLOBAL", raising=False)
    monkeypatch.delenv("GIT_DIR", raising=False)
    for namn, varde in GIT_MILJO.items():
        monkeypatch.setenv(namn, varde)
    _svara_som_nono(monkeypatch, f"nono {LAGSTA}")


def _svara_som_nono(monkeypatch: pytest.MonkeyPatch, utdata: str, kod: int = 0) -> None:
    monkeypatch.setenv("FALSK_NONO_UTDATA", utdata)
    monkeypatch.setenv("FALSK_NONO_KOD", str(kod))


def _skapa_klonen(klon: Path) -> None:
    (klon / "agent").mkdir(parents=True)
    shutil.copy(ROT / "agent" / "gitconfig", klon / "agent" / "gitconfig")


def _skriv_installningarna(fil: Path, text: str = INSTALLNINGAR) -> None:
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(text, encoding="utf-8")


@pytest.fixture
def hemmet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Hemmet:
    hem = tmp_path / "hem"
    hem.mkdir()
    (hem / ".gitconfig").write_text("[safe]\n\tbareRepository = explicit\n", encoding="utf-8")
    hemmet = Hemmet(hem=hem, bin=tmp_path / "bin")
    _skapa_falsk_nono(hemmet.bin)
    _satt_miljon(monkeypatch, hemmet)
    _skapa_klonen(hemmet.platser.klon)
    _skriv_installningarna(hemmet.platser.installningar)
    return hemmet


def _skapa_worktreen(
    repo: Path, worktree: Path, origin: str = "https://github.com/exempel/repo.git"
) -> Path:
    """Ett repo med en commit och en adress till origin, och en worktree till det."""
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet")
    _git(repo, "remote", "add", "origin", origin)
    _git(repo, "commit", "--quiet", "--allow-empty", "--message", "feat: start")
    _git(repo, "worktree", "add", "--quiet", "-b", "gren", str(worktree))
    return worktree


@pytest.fixture
def worktree(hemmet: Hemmet) -> Path:
    tmp = hemmet.hem.parent
    return _skapa_worktreen(tmp / "repo", tmp / "worktree")


# --- Platserna --------------------------------------------------------------------------


def test_platserna_raknas_fran_hemkatalogen(tmp_path: Path) -> None:
    platser = skript.Platser.fran_hemmet(tmp_path)

    assert platser.klon == tmp_path / ".local/share/dj-piggvar-agent/regler"
    assert platser.agentens_katalog == tmp_path / ".local/share/dj-piggvar-agent/hem"
    assert platser.installningar == tmp_path / ".config/dj-piggvar-agent/installningar"
    assert platser.sessioner == tmp_path / ".local/state/dj-piggvar-agent/sessioner"


# --- nono -------------------------------------------------------------------------------


def test_versionen_av_nono_lases_ur_svaret_pa_version(
    hemmet: Hemmet, monkeypatch: pytest.MonkeyPatch
) -> None:
    _svara_som_nono(monkeypatch, "nono 0.85.1\nnågot mer")

    assert skript.las_nonos_version() == "0.85.1"


def test_en_nono_som_saknas_stoppar_starten(
    hemmet: Hemmet, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(hemmet.hem / "tom"))

    with pytest.raises(skript.Startfel, match="nono saknas"):
        skript.las_nonos_version()


def test_en_nono_som_fallerar_pa_version_stoppar_starten(
    hemmet: Hemmet, monkeypatch: pytest.MonkeyPatch
) -> None:
    _svara_som_nono(monkeypatch, f"nono {LAGSTA}", kod=2)

    with pytest.raises(skript.Startfel, match="nono saknas"):
        skript.las_nonos_version()


def test_en_version_som_inte_gar_att_lasa_stoppar_starten(
    hemmet: Hemmet, monkeypatch: pytest.MonkeyPatch
) -> None:
    _svara_som_nono(monkeypatch, "nono utvecklingsversion")

    with pytest.raises(skript.Startfel, match="nono utvecklingsversion"):
        skript.las_nonos_version()


@pytest.mark.parametrize("versionen", ["0.83.0", "0.9.0", "0.79.12"])
def test_en_aldre_nono_stoppar_starten(versionen: str) -> None:
    """0.9.0 är äldre än 0.84.0, fast texten sorteras efter den."""
    with pytest.raises(skript.Startfel) as fel:
        skript.kontrollera_nono(versionen)

    assert versionen in str(fel.value)
    assert LAGSTA in str(fel.value)


@pytest.mark.parametrize("versionen", ["0.85.0", "0.84.10", "1.0.0"])
def test_en_nyare_nono_ger_en_varning(versionen: str, capsys: pytest.CaptureFixture[str]) -> None:
    skript.kontrollera_nono(versionen)

    assert f"varning: nono {versionen}" in capsys.readouterr().err


def test_den_provade_nono_ger_ingen_varning(capsys: pytest.CaptureFixture[str]) -> None:
    skript.kontrollera_nono(LAGSTA)

    assert capsys.readouterr().err == ""


# --- Inställningarna --------------------------------------------------------------------


def test_installningar_som_saknas_stoppar_starten(tmp_path: Path) -> None:
    with pytest.raises(skript.Startfel, match="Inställningarna saknas"):
        skript.las_installningar(tmp_path / "installningar")


def test_den_forsta_raden_med_ett_namn_galler_och_rader_utan_likamed_hoppas_over(
    tmp_path: Path,
) -> None:
    fil = tmp_path / "installningar"
    _skriv_installningarna(fil, "# kommentar\nNAMN=forsta\nNAMN=andra\nTOM=\n")

    assert skript.las_installningar(fil) == {"NAMN": "forsta", "TOM": ""}


@pytest.mark.parametrize("namnet", ["DJPIGGVAR_AGENT_NYCKEL", "DJPIGGVAR_CLAUDE_TOKEN"])
@pytest.mark.parametrize("vardet", [None, ""], ids=["saknas", "tomt"])
def test_en_installning_som_kravs_och_saknas_stoppar_starten(
    namnet: str, vardet: str | None
) -> None:
    installningar = {"DJPIGGVAR_AGENT_NYCKEL": "op://a/b", "DJPIGGVAR_CLAUDE_TOKEN": "op://a/c"}
    del installningar[namnet]
    if vardet is not None:
        installningar[namnet] = vardet

    with pytest.raises(skript.Startfel, match=namnet):
        skript.kontrollera_installningar(installningar)


def test_installningarna_som_kravs_racker(tmp_path: Path) -> None:
    fil = tmp_path / "installningar"
    _skriv_installningarna(fil)

    skript.kontrollera_installningar(skript.las_installningar(fil))


# --- Worktreen --------------------------------------------------------------------------


def test_en_worktree_som_inte_finns_stoppar_starten(tmp_path: Path) -> None:
    with pytest.raises(skript.Startfel, match="Worktreen finns inte"):
        skript.las_worktree(str(tmp_path / "finns-inte"))


def test_en_katalog_utan_git_stoppar_starten(hemmet: Hemmet, tmp_path: Path) -> None:
    katalogen = tmp_path / "utan-git"
    katalogen.mkdir()

    with pytest.raises(skript.Startfel, match="Inte en git-worktree"):
        skript.las_worktree(str(katalogen))


def test_worktreens_sokvagar_ar_upplosta(hemmet: Hemmet, worktree: Path) -> None:
    lanken = hemmet.hem.parent / "worktree-via-lank"
    lanken.symlink_to(worktree, target_is_directory=True)
    repot = (hemmet.hem.parent / "repo").resolve()

    las = skript.las_worktree(str(lanken))

    assert las.katalog == worktree.resolve()
    assert las.gitdir == repot / ".git"
    assert las.egen_gitdata == repot / ".git" / "worktrees" / "worktree"


# --- Agentens katalog -------------------------------------------------------------------


def _till_en_katalog(tmp_path: Path) -> Path:
    malet = tmp_path / "agarens"
    malet.mkdir()
    return malet


def _till_ingenting(tmp_path: Path) -> Path:
    return tmp_path / "finns-inte"


@pytest.mark.parametrize("malet", [_till_en_katalog, _till_ingenting])
def test_agentens_katalog_som_lank_stoppar_starten(
    tmp_path: Path, malet: Callable[[Path], Path]
) -> None:
    """En länk där en katalog väntas (granskningen av #69)."""
    katalogen = tmp_path / "hem"
    katalogen.symlink_to(malet(tmp_path), target_is_directory=True)

    with pytest.raises(skript.Startfel, match="Agentens katalog är en länk"):
        skript.upplos_agentens_katalog(katalogen)


def test_agentens_katalog_loses_upp_nar_hemmet_nas_genom_en_lank(tmp_path: Path) -> None:
    hemmet = tmp_path / "hemmet"
    (hemmet / "hem").mkdir(parents=True)
    lanken = tmp_path / "hemmet-via-lank"
    lanken.symlink_to(hemmet, target_is_directory=True)

    assert skript.upplos_agentens_katalog(lanken / "hem") == (hemmet / "hem").resolve()


# --- Gits data --------------------------------------------------------------------------


def _worktreen_med_gitdir(gitdir: Path) -> skript.Worktree:
    return skript.Worktree(
        katalog=Path("/arbete/worktree"), gitdir=gitdir, egen_gitdata=gitdir / "worktrees" / "w"
    )


@pytest.mark.parametrize(
    "gitdir",
    [Path("/agenten/hem"), Path("/agenten/hem/repo/.git")],
    ids=["agentens-katalog", "under-agentens-katalog"],
)
def test_gits_data_i_agentens_katalog_stoppar_starten(gitdir: Path) -> None:
    with pytest.raises(skript.Startfel, match="gits data i agentens katalog"):
        skript.kontrollera_gits_data(_worktreen_med_gitdir(gitdir), Path("/agenten/hem"))


def test_en_katalog_som_borjar_som_agentens_ar_inte_agentens() -> None:
    worktreen = _worktreen_med_gitdir(Path("/agenten/hem-annan/.git"))

    skript.kontrollera_gits_data(worktreen, Path("/agenten/hem"))


def test_huvudutcheckningen_stoppar_starten() -> None:
    worktreen = skript.Worktree(
        katalog=Path("/arbete/repo"),
        gitdir=Path("/arbete/repo/.git"),
        egen_gitdata=Path("/arbete/repo/.git"),
    )

    with pytest.raises(skript.Startfel, match="egen worktree"):
        skript.kontrollera_gits_data(worktreen, Path("/agenten/hem"))


def test_en_riktig_worktree_med_gits_data_i_agentens_katalog_stoppar_starten(
    hemmet: Hemmet,
) -> None:
    agentens = hemmet.platser.agentens_katalog
    worktree = _skapa_worktreen(agentens / "repo", hemmet.hem.parent / "worktree-i-agentens")
    worktreen = skript.las_worktree(str(worktree))

    with pytest.raises(skript.Startfel, match="gits data i agentens katalog"):
        skript.kontrollera_gits_data(worktreen, skript.upplos_agentens_katalog(agentens))


# --- safe.bareRepository ----------------------------------------------------------------


@pytest.mark.parametrize("gitconfig", ["", "[safe]\n\tbareRepository = all\n"])
def test_utan_safe_bare_repository_explicit_stoppar_starten(hemmet: Hemmet, gitconfig: str) -> None:
    (hemmet.hem / ".gitconfig").write_text(gitconfig, encoding="utf-8")

    with pytest.raises(skript.Startfel, match=r"safe\.bareRepository explicit"):
        skript.kontrollera_safe_bare_repository()


def test_safe_bare_repository_explicit_racker(hemmet: Hemmet) -> None:
    skript.kontrollera_safe_bare_repository()


# --- Eget repo och undermodul -----------------------------------------------------------


def _en_katalog_med_git(worktree: Path) -> None:
    (worktree / "underkatalog" / "djup" / ".git").mkdir(parents=True)


def _en_fil_med_git(worktree: Path) -> None:
    (worktree / "underkatalog").mkdir()
    (worktree / "underkatalog" / ".git").write_text("gitdir: /annat\n", encoding="utf-8")


def _en_undermodul(worktree: Path) -> None:
    _git(
        worktree,
        "update-index",
        "--add",
        "--cacheinfo",
        f"160000,{UNDERMODULENS_OBJEKT},modul",
    )


@pytest.mark.parametrize("forberedelsen", [_en_katalog_med_git, _en_fil_med_git, _en_undermodul])
def test_ett_eget_repo_eller_en_undermodul_stoppar_starten(
    worktree: Path, forberedelsen: Callable[[Path], None]
) -> None:
    forberedelsen(worktree)

    with pytest.raises(skript.Startfel, match="eget repo eller en undermodul"):
        skript.kontrollera_inget_eget_repo(worktree)


def test_en_worktree_med_bara_sin_egen_git_och_vanliga_filer_godtas(worktree: Path) -> None:
    (worktree / "underkatalog").mkdir()
    (worktree / "underkatalog" / "fil.txt").write_text("text\n", encoding="utf-8")

    skript.kontrollera_inget_eget_repo(worktree)


# --- Sökvägar med radbrytning -----------------------------------------------------------


def test_en_sokvag_med_radbrytning_stoppar_starten() -> None:
    with pytest.raises(skript.Startfel, match="radbrytning"):
        skript.kontrollera_utan_radbrytning(Path("/arbete/ok"), Path("/arbete/en\nannan"))


def test_sokvagar_utan_radbrytning_godtas() -> None:
    skript.kontrollera_utan_radbrytning(Path("/arbete/en"), Path("/arbete/annan"))


# --- Skrivningen ------------------------------------------------------------------------


def test_en_ny_katalog_skapas(tmp_path: Path) -> None:
    skript.skapa_ny_katalog(tmp_path / "ny")

    assert (tmp_path / "ny").is_dir()


@pytest.mark.parametrize("malet", [_till_en_katalog, _till_ingenting])
def test_en_lank_dar_en_ny_katalog_ska_skapas_stoppar_utan_att_skapa_genom_den(
    tmp_path: Path, malet: Callable[[Path], Path]
) -> None:
    lankens_mal = malet(tmp_path)
    katalogen = tmp_path / "ny"
    katalogen.symlink_to(lankens_mal, target_is_directory=True)

    with pytest.raises(skript.Startfel, match="Kunde inte skapa en ny katalog"):
        skript.skapa_ny_katalog(katalogen)

    assert not lankens_mal.exists() or not any(lankens_mal.iterdir())


def test_en_katalog_som_redan_finns_stoppar_starten(tmp_path: Path) -> None:
    (tmp_path / "finns").mkdir()

    with pytest.raises(skript.Startfel, match="Kunde inte skapa en ny katalog"):
        skript.skapa_ny_katalog(tmp_path / "finns")


def test_gitconfig_utan_anvandare_i_origin_ar_klonens(hemmet: Hemmet) -> None:
    klon = hemmet.platser.klon
    klonens = (klon / "agent" / "gitconfig").read_text(encoding="utf-8")

    assert skript.gitconfig_text(klon, "https://github.com/exempel/repo.git") == klonens


def test_gitconfig_tar_bort_anvandaren_i_origin(hemmet: Hemmet) -> None:
    text = skript.gitconfig_text(hemmet.platser.klon, "https://agare@github.com/exempel/r.git")

    assert text.endswith('[url "https://github.com/"]\n\tinsteadOf = https://agare@github.com/\n')


def test_sessionen_far_en_ny_katalog_och_ett_eget_hem(hemmet: Hemmet) -> None:
    platser = hemmet.platser

    sessionen = skript.skapa_sessionen(platser, platser.agentens_katalog)

    assert sessionen.namn.startswith("djp-")
    assert sessionen.katalog.parent == platser.sessioner
    assert sessionen.katalog.name.endswith(sessionen.namn)
    assert (sessionen.katalog / "delat").is_dir()
    assert sessionen.hem == platser.agentens_katalog / sessionen.namn
    assert sessionen.hem.is_dir()


def _skapa_sessionen(hemmet: Hemmet) -> skript.Sessionen:
    platser = hemmet.platser
    return skript.skapa_sessionen(platser, skript.upplos_agentens_katalog(platser.agentens_katalog))


def test_profilen_och_gitconfig_skrivs_i_sessionens_katalog(hemmet: Hemmet, worktree: Path) -> None:
    sessionen = _skapa_sessionen(hemmet)
    installningar = skript.las_installningar(hemmet.platser.installningar)

    skript.skriv_profilen(
        sessionen, skript.las_worktree(str(worktree)), hemmet.platser.klon, installningar
    )

    gitconfig = (sessionen.katalog / "delat" / "gitconfig").read_text(encoding="utf-8")
    assert "name = dj-piggvar-agent[bot]" in gitconfig
    profilen = json.loads((sessionen.katalog / "profil.json").read_text(encoding="utf-8"))
    assert str(sessionen.hem) in profilen["filesystem"]["allow"]


def test_ett_fel_i_profilen_stoppar_starten(hemmet: Hemmet, worktree: Path) -> None:
    sessionen = _skapa_sessionen(hemmet)
    installningar = {
        "DJPIGGVAR_CLAUDE_TOKEN": "op://agent/claude",
        "DJPIGGVAR_CODESCENE_TOKEN": "ett-varde-och-ingen-plats",
    }

    with pytest.raises(skript.Startfel, match="Profilen kunde inte skapas"):
        skript.skriv_profilen(
            sessionen, skript.las_worktree(str(worktree)), hemmet.platser.klon, installningar
        )

    assert not (sessionen.katalog / "profil.json").exists()


# --- Hela starten -----------------------------------------------------------------------


def test_forberedelsen_svarar_med_raderna_till_starten(hemmet: Hemmet, worktree: Path) -> None:
    rader = skript.forbered(str(worktree), hemmet.platser)

    namn, katalog, worktreen, nyckel, tjanstekonto = rader
    assert Path(katalog).name.endswith(namn)
    assert (Path(katalog) / "profil.json").is_file()
    assert worktreen == str(worktree.resolve())
    assert nyckel == "op://agent/nyckel"
    assert tjanstekonto == ""


def test_forberedelsen_svarar_med_tjanstekontots_plats(hemmet: Hemmet, worktree: Path) -> None:
    plats = "op://agent/tjanstekonto"
    _skriv_installningarna(
        hemmet.platser.installningar, f"{INSTALLNINGAR}DJPIGGVAR_TJANSTEKONTO={plats}\n"
    )

    assert skript.forbered(str(worktree), hemmet.platser)[-1] == plats


def test_en_kontroll_som_stoppar_skapar_ingen_session(hemmet: Hemmet) -> None:
    huvudutcheckningen = hemmet.hem.parent / "repo"
    _skapa_worktreen(huvudutcheckningen, hemmet.hem.parent / "worktree")

    with pytest.raises(skript.Startfel, match="egen worktree"):
        skript.forbered(str(huvudutcheckningen), hemmet.platser)

    assert not hemmet.platser.sessioner.exists()
    assert not hemmet.platser.agentens_katalog.exists()


def test_main_skriver_raderna_pa_stdout(
    hemmet: Hemmet, worktree: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert skript.main([str(worktree)]) == 0

    utdata = capsys.readouterr()
    assert utdata.out.splitlines()[2] == str(worktree.resolve())
    assert utdata.err == ""


def test_main_skriver_felet_pa_stderr(
    hemmet: Hemmet, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert skript.main([str(tmp_path / "finns-inte")]) == 1

    utdata = capsys.readouterr()
    assert utdata.out == ""
    assert utdata.err.startswith("start: Worktreen finns inte")


@pytest.mark.parametrize("argumenten", [[], ["en", "två"]], ids=["inget", "två"])
def test_main_utan_exakt_en_worktree_stoppar(
    argumenten: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert skript.main(argumenten) == 1

    assert "Ange sessionens worktree" in capsys.readouterr().err


def test_skriptet_avslutar_med_mains_kod(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", [str(SKRIPTET)])

    with pytest.raises(SystemExit) as avslut:
        runpy.run_path(str(SKRIPTET), run_name="__main__")

    assert avslut.value.code == 1
    assert "Ange sessionens worktree" in capsys.readouterr().err
