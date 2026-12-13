"""Skriptet som skapar nono-profilen för en autonom session (research R34 punkt 2, T196)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agentprofil as skript

WORKTREE = "/Users/agare/orca/dj-piggvar/Övergripande-frågor"
GITDIR = "/Users/agare/repon/dj-piggvar/.git"
KLON = "/Users/agare/.local/share/dj-piggvar-agent/regler"
HEM = "/Users/agare/.local/share/dj-piggvar-agent/hem"
CLAUDE_TOKEN = "op://valv/claude/credential"
REPO = "/repos/Zappiamo-AB/dj-piggvar"


def _session(codescene_token: str = "") -> skript.Session:
    return skript.Session(
        worktree=WORKTREE,
        gitdir=GITDIR,
        klon=KLON,
        hem=HEM,
        claude_token=CLAUDE_TOKEN,
        codescene_token=codescene_token,
    )


def _profil(codescene_token: str = "") -> dict[str, object]:
    return skript.profil(_session(codescene_token))


def _regler() -> list[str]:
    return skript.skrivskydd(_session())


def _tillatna_anrop() -> list[dict[str, str]]:
    return skript.github_anrop()


def test_skydden_i_worktreen_gar_att_lasa_men_inte_skriva() -> None:
    regler = _regler()
    assert f'(deny file-write* (subpath "{WORKTREE}/.claude"))' in regler
    assert f'(deny file-write* (subpath "{WORKTREE}/.github"))' in regler
    assert f'(deny file-write* (subpath "{WORKTREE}/agent"))' in regler
    assert f'(deny file-write* (literal "{WORKTREE}/.mcp.json"))' in regler


def test_skripten_som_skyddar_sessionen_ar_skrivskyddade() -> None:
    regler = _regler()
    for skyddat in ("agenttoken.py", "agentprofil.py", "agentskydd.py"):
        assert f'(deny file-write* (literal "{WORKTREE}/scripts/{skyddat}"))' in regler


def test_gits_krokar_och_konfiguration_ar_skrivskyddade() -> None:
    """Git kör dem också när ägaren eller Orca kör git utanför sandlådan."""
    regler = _regler()
    assert f'(deny file-write* (subpath "{GITDIR}/hooks"))' in regler
    assert f'(deny file-write* (literal "{GITDIR}/config"))' in regler


def test_worktreens_pekare_till_gits_data_ar_skrivskyddad() -> None:
    """Filen `.git` i en worktree säger var gits data ligger. En ändrad pekare kan få git att
    läsa en konfiguration som sessionen har skrivit, också utanför sandlådan."""
    assert f'(deny file-write* (literal "{WORKTREE}/.git"))' in _regler()


def test_pekarfilerna_i_alla_worktrees_ar_skrivskyddade() -> None:
    """Gäller alla worktrees, så att en session inte kan peka om en annan sessions git."""
    monster = "/Users/agare/repon/dj-piggvar/\\.git/worktrees/[^/]+"
    filer = "(commondir|gitdir|config|config\\.worktree)"
    assert f'(deny file-write* (regex #"^{monster}/{filer}$"))' in _regler()


def test_en_worktrees_katalog_i_gits_data_gar_inte_att_byta_ut() -> None:
    """Annars kan en förberedd katalog med egen konfiguration flyttas in på dess plats."""
    monster = "/Users/agare/repon/dj-piggvar/\\.git/worktrees/[^/]+"
    assert f'(deny file-write-create file-write-unlink (regex #"^{monster}$"))' in _regler()


def test_huvudutcheckningens_worktree_konfiguration_ar_skrivskyddad() -> None:
    assert f'(deny file-write* (literal "{GITDIR}/config.worktree"))' in _regler()


def test_tecken_med_betydelse_i_ett_monster_tas_bokstavligt() -> None:
    assert skript.bokstavligt("/a.b/c+d") == "/a\\.b/c\\+d"


def test_en_sokvag_som_kan_bryta_en_regel_avvisas() -> None:
    session = skript.Session(
        worktree='/Users/agare/prov")) (allow file-write* (subpath "/',
        gitdir=GITDIR,
        klon=KLON,
        hem=HEM,
        claude_token=CLAUDE_TOKEN,
        codescene_token="",
    )
    with pytest.raises(skript.Profilfel):
        skript.skrivskydd(session)


def test_en_relativ_sokvag_avvisas() -> None:
    session = skript.Session("worktree", GITDIR, KLON, HEM, CLAUDE_TOKEN, "")
    with pytest.raises(skript.Profilfel):
        skript.profil(session)


def test_skrivratt_bara_till_gits_data_och_agentens_katalog() -> None:
    filsystem = _profil()["filesystem"]
    assert isinstance(filsystem, dict)
    assert filsystem["allow"] == [GITDIR, HEM]


def test_klonen_med_reglerna_gar_bara_att_lasa() -> None:
    filsystem = _profil()["filesystem"]
    assert isinstance(filsystem, dict)
    assert KLON in filsystem["read"]
    assert KLON not in filsystem["allow"]


def test_token_hamtas_med_skriptet_i_klonen_inte_i_worktreen() -> None:
    hamtning = _profil()["credential_capture"]
    assert isinstance(hamtning, dict)
    for namn in ("github", "github_git"):
        kommando = hamtning[namn]["command"]
        assert kommando[1] == f"{KLON}/scripts/agenttoken.py"
        assert WORKTREE not in " ".join(kommando)
    assert hamtning["github_git"]["command"][-1] == "--git"


def test_natverket_ar_en_lista_over_tillatna_vardar() -> None:
    natverk = _profil()["network"]
    assert isinstance(natverk, dict)
    assert natverk["network_profile"] is None
    assert set(natverk["allow_domain"]) == {
        "api.anthropic.com",
        "api.github.com",
        "github.com",
        "pypi.org",
        "files.pythonhosted.org",
        "registry.npmjs.org",
    }


def test_merge_och_graphql_ar_inte_tillatna_anrop() -> None:
    for anrop in _tillatna_anrop():
        assert "merge" not in anrop["path"]
        assert "graphql" not in anrop["path"]
        assert "rulesets" not in anrop["path"]


def test_bara_lasning_ar_tillaten_utanfor_repot() -> None:
    for anrop in _tillatna_anrop():
        assert anrop["method"] == "GET" or anrop["path"].startswith(REPO)


def test_sessionen_kan_skapa_pr_och_kommentera() -> None:
    anrop = _tillatna_anrop()
    assert {"method": "POST", "path": f"{REPO}/pulls"} in anrop
    assert {"method": "POST", "path": f"{REPO}/issues/*/comments"} in anrop


def test_claude_loggar_in_genom_proxyn_med_token_fran_1password() -> None:
    natverk = _profil()["network"]
    assert isinstance(natverk, dict)
    vag = natverk["custom_credentials"]["anthropic"]
    assert vag["upstream"] == "https://api.anthropic.com"
    assert vag["credential_key"] == CLAUDE_TOKEN
    assert vag["env_var"] == "CLAUDE_CODE_OAUTH_TOKEN"


def test_platsen_for_claude_token_maste_vara_i_1password() -> None:
    session = skript.Session(WORKTREE, GITDIR, KLON, HEM, "sk-ant-inte-en-plats", "")
    with pytest.raises(skript.Profilfel):
        skript.profil(session)


def test_bara_en_kort_lista_miljovariabler_slapps_in() -> None:
    miljo = _profil()["environment"]
    assert isinstance(miljo, dict)
    tillatna = miljo["allow_vars"]
    assert "PATH" in tillatna
    assert "HOME" in tillatna
    for namn in tillatna:
        assert "TOKEN" not in namn
        assert not namn.startswith(("ORCA", "DJPIGGVAR", "OP_", "AWS"))


def test_sessionen_far_egna_kataloger_for_konfiguration_och_cachar() -> None:
    miljo = _profil()["environment"]
    assert isinstance(miljo, dict)
    satta = miljo["set_vars"]
    assert satta["CLAUDE_CONFIG_DIR"] == f"{HEM}/claude"
    assert satta["GIT_CONFIG_GLOBAL"] == f"{HEM}/gitconfig"
    assert satta["GH_CONFIG_DIR"] == f"{HEM}/gh"
    assert satta["UV_CACHE_DIR"] == f"{HEM}/uv-cache"
    assert satta["JSII_RUNTIME_PACKAGE_CACHE_ROOT"] == f"{HEM}/jsii-cache"


def test_utan_codescene_token_finns_ingen_hemlighet_i_miljon() -> None:
    assert "env_credentials" not in _profil()


def test_codescene_token_lases_fran_1password_nar_den_ar_angiven() -> None:
    profil = _profil(codescene_token="op://valv/codescene/credential")
    assert profil["env_credentials"] == {"op://valv/codescene/credential": "CS_ACCESS_TOKEN"}


def test_codescene_verktygets_cache_gar_att_lasa_men_inte_skriva() -> None:
    """MCP:n packar upp sitt verktyg i ägarens cache. Sandlådan läser det bara därifrån."""
    filsystem = _profil(codescene_token="op://valv/codescene/credential")["filesystem"]
    assert isinstance(filsystem, dict)
    assert skript.CODESCENE_CACHE in filsystem["read"]
    assert skript.CODESCENE_CACHE not in filsystem["allow"]


def test_codescene_nas_bara_nar_token_ar_angiven() -> None:
    utan = _profil()["network"]
    med = _profil(codescene_token="op://valv/codescene/credential")["network"]
    assert isinstance(utan, dict)
    assert isinstance(med, dict)
    assert "api.codescene.io" not in utan["allow_domain"]
    assert "api.codescene.io" in med["allow_domain"]


def test_codescene_far_en_egen_katalog_och_bara_granskningsverktygen() -> None:
    """Ägarens katalog för CodeScene-MCP:n har ägarens inloggning och nås inte från sandlådan."""
    miljo = _profil(codescene_token="op://valv/codescene/credential")["environment"]
    assert isinstance(miljo, dict)
    satta = miljo["set_vars"]
    assert satta["CS_CONFIG_DIR"] == f"{HEM}/codescene"
    verktyg = satta["CS_ENABLED_TOOLS"].split(",")
    assert "code_health_review" in verktyg
    for farligt in ("login", "logout", "set_config", "rules_config_set_rule"):
        assert farligt not in verktyg


def test_profilen_gar_att_skriva_som_json() -> None:
    assert json.loads(json.dumps(_profil()))["workdir"] == {"access": "readwrite"}


@pytest.mark.skipif(shutil.which("nono") is None, reason="nono är inte installerat")
def test_nono_godkanner_profilen(tmp_path: Path) -> None:
    fil = tmp_path / "profil.json"
    fil.write_text(json.dumps(_profil(codescene_token="op://valv/codescene/credential")))
    svar = subprocess.run(
        ("nono", "profile", "validate", str(fil)), capture_output=True, text=True, check=False
    )
    assert svar.returncode == 0, svar.stdout + svar.stderr
