"""Skriptet som hämtar en kortlivad token för GitHub-appen (research R34 punkt 2, T196)."""

import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import agenttoken as skript

NU = 1_800_000_000
GILTIG_HOGST = 600  # GitHubs gräns från iat till exp


def _avkoda(del_av_jwt: str) -> dict[str, int | str]:
    utfyllnad = "=" * (-len(del_av_jwt) % 4)
    avkodad: dict[str, int | str] = json.loads(base64.urlsafe_b64decode(del_av_jwt + utfyllnad))
    return avkodad


@pytest.fixture(scope="module")
def nyckel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """En provnyckel som bara finns under testet."""
    sokvag = tmp_path_factory.mktemp("nyckel") / "prov.pem"
    subprocess.run(
        ("openssl", "genrsa", "-out", str(sokvag), "2048"), check=True, capture_output=True
    )
    return sokvag


def test_base64url_saknar_utfyllnad_och_tecken_som_inte_far_sta_i_en_url() -> None:
    assert skript.base64url(b"\xfb\xff\xfe") == "-__-"
    assert skript.base64url(b"a") == "YQ"


def test_det_som_signeras_ar_huvud_och_innehall() -> None:
    huvud, innehall = skript.osignerad_jwt(NU).split(".")
    assert _avkoda(huvud) == {"alg": "RS256", "typ": "JWT"}
    assert _avkoda(innehall)["iss"] == skript.APP_ID


def test_jwt_galler_fran_en_minut_bakat_och_hogst_tio_minuter() -> None:
    innehall = _avkoda(skript.osignerad_jwt(NU).split(".")[1])
    assert innehall["iat"] == NU - 60
    assert innehall["exp"] == NU + 540
    assert GILTIG_HOGST >= skript.GILTIG_SEKUNDER + skript.BAKAT_SEKUNDER


def test_signaturen_gar_att_kontrollera_med_den_publika_nyckeln(
    nyckel: Path, tmp_path: Path
) -> None:
    jwt = skript.signera(skript.osignerad_jwt(NU), nyckel.read_text())
    osignerad, _, signatur = jwt.rpartition(".")
    signatur_fil = tmp_path / "signatur"
    signatur_fil.write_bytes(base64.urlsafe_b64decode(signatur + "=="))
    publik = tmp_path / "publik.pem"
    subprocess.run(
        ("openssl", "rsa", "-in", str(nyckel), "-pubout", "-out", str(publik)),
        check=True,
        capture_output=True,
    )
    kontroll = subprocess.run(
        ("openssl", "dgst", "-sha256", "-verify", str(publik), "-signature", str(signatur_fil)),
        input=osignerad.encode(),
        capture_output=True,
        check=False,
    )
    assert kontroll.returncode == 0, kontroll.stderr


def test_en_trasig_nyckel_ger_ett_fel_utan_nyckeln_i_texten() -> None:
    with pytest.raises(skript.Tokenfel) as fel:
        skript.signera(skript.osignerad_jwt(NU), "inte en nyckel")
    assert "inte en nyckel" not in str(fel.value)


def test_forfragan_galler_installationen_och_bara_det_har_repot() -> None:
    forfragan = skript.tokenforfragan("jwt-text")
    assert forfragan.full_url == (
        f"https://api.github.com/app/installations/{skript.INSTALLATION_ID}/access_tokens"
    )
    assert forfragan.get_method() == "POST"
    assert forfragan.get_header("Authorization") == "Bearer jwt-text"
    assert isinstance(forfragan.data, bytes)
    assert json.loads(forfragan.data)["repositories"] == ["dj-piggvar"]


def test_forfragan_ber_inte_om_ratt_till_arbetsfloden() -> None:
    forfragan = skript.tokenforfragan("jwt-text")
    assert isinstance(forfragan.data, bytes)
    rattigheter = json.loads(forfragan.data)["permissions"]
    assert rattigheter == {"contents": "write", "pull_requests": "write", "issues": "write"}
    assert "workflows" not in rattigheter


def test_token_lases_ur_svaret() -> None:
    assert skript.las_token('{"token": "ghs_prov", "expires_at": "2026-12-13T10:00:00Z"}') == (
        "ghs_prov"
    )


def test_svar_utan_token_ger_fel() -> None:
    with pytest.raises(skript.Tokenfel):
        skript.las_token('{"message": "Bad credentials"}')


def test_nyckelns_plats_lases_fran_miljon() -> None:
    miljo = {skript.NYCKEL_VARIABEL: "op://valv/objekt/falt"}
    assert skript.nyckelns_plats(miljo) == "op://valv/objekt/falt"


def test_utan_nyckelns_plats_sager_felet_vad_som_saknas() -> None:
    with pytest.raises(skript.Tokenfel) as fel:
        skript.nyckelns_plats({})
    assert skript.NYCKEL_VARIABEL in str(fel.value)


def test_nyckelns_plats_maste_vara_i_1password() -> None:
    with pytest.raises(skript.Tokenfel):
        skript.nyckelns_plats({skript.NYCKEL_VARIABEL: "/Users/nagon/nyckel.pem"})


def test_op_far_inte_connect_eller_sparade_sessioner_fran_miljon() -> None:
    """De inloggningarna sätter starten aldrig, så de kommer från någon annan."""
    miljo = {
        "PATH": "/usr/bin",
        "OP_CONNECT_HOST": "https://connect.example",
        "OP_CONNECT_TOKEN": "hemligt",
        "OP_SESSION_mittkonto": "hemligt",
    }
    assert skript.op_miljo(miljo) == {"PATH": "/usr/bin"}


def test_op_far_tjanstekontots_token_som_starten_har_satt() -> None:
    """Tjänstekontot når bara agentens valv (research R34, T211). `agent/start.sh` tar bort
    variabeln ur ägarens miljö och sätter den själv för proxyn."""
    miljo = {"PATH": "/usr/bin", "OP_SERVICE_ACCOUNT_TOKEN": "ops_tjanstekonto"}
    assert skript.op_miljo(miljo) == miljo


def test_utan_tjanstekonto_laser_op_genom_appen() -> None:
    assert skript.op_miljo({"PATH": "/usr/bin"}) == {"PATH": "/usr/bin"}


def test_ett_program_som_saknas_ger_ett_fel_som_gar_att_lasa() -> None:
    with pytest.raises(skript.Tokenfel) as fel:
        skript.kor(("programmet-som-inte-finns",))
    assert "programmet-som-inte-finns" in str(fel.value)


def test_svar_som_inte_ar_json_ger_fel() -> None:
    with pytest.raises(skript.Tokenfel):
        skript.las_token("<html>502 Bad Gateway</html>")


def test_utan_op_ger_lasningen_fel_utan_platsen_i_texten() -> None:
    """Sökvägen i PATH finns inte, så `op` saknas. Platsen i 1Password ska inte stå i felet."""
    miljo = {"PATH": str(Path(__file__).parent / "saknas")}
    with pytest.raises(skript.Tokenfel) as fel:
        skript.las_nyckel("op://valv/objekt/falt", miljo)
    assert "op://" not in str(fel.value)


TJANSTEKONTO_VARIABEL = "OP_SERVICE_ACCOUNT_TOKEN"
PLATS = "op://agentvalv/app-nyckel/private-key"


@pytest.fixture
def op_som_nekar(tmp_path: Path) -> str:
    """En katalog för PATH med ett `op` som alltid misslyckas, som när inloggningen nekas."""
    op = tmp_path / "op"
    op.write_text("#!/bin/sh\nexit 1\n")
    op.chmod(0o755)
    return str(tmp_path)


def _felet_nar_lasningen_misslyckas(miljo: dict[str, str]) -> str:
    with pytest.raises(skript.Tokenfel) as fel:
        skript.las_nyckel(PLATS, miljo)
    return str(fel.value)


def test_felet_namner_tjanstekontots_variabel_nar_den_finns_i_miljon(op_som_nekar: str) -> None:
    """Körs skriptet för hand i en terminal med en gammal token i miljön försöker `op` logga in
    med den (research R34, T211). Felet ska då peka på variabeln, inte bara på 1Password-appen."""
    text = _felet_nar_lasningen_misslyckas(
        {"PATH": op_som_nekar, TJANSTEKONTO_VARIABEL: "ops_gammal_token"}
    )
    assert TJANSTEKONTO_VARIABEL in text


def test_felet_med_tjanstekontots_variabel_har_varken_vardet_eller_platsen(
    op_som_nekar: str,
) -> None:
    text = _felet_nar_lasningen_misslyckas(
        {"PATH": op_som_nekar, TJANSTEKONTO_VARIABEL: "ops_gammal_token"}
    )
    assert TJANSTEKONTO_VARIABEL in text
    assert "ops_gammal_token" not in text
    assert "op://" not in text
    assert "agentvalv" not in text


def test_felet_namner_inte_tjanstekontots_variabel_nar_den_saknas_i_miljon(
    op_som_nekar: str,
) -> None:
    """Utan variabeln läser `op` genom 1Password-appen, och då hör variabeln inte till felet."""
    text = _felet_nar_lasningen_misslyckas({"PATH": op_som_nekar})
    assert text != ""
    assert TJANSTEKONTO_VARIABEL not in text
    assert "op://" not in text


def test_main_utan_nyckelns_plats_ger_slutkod_1_och_ett_meddelande(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(skript.NYCKEL_VARIABEL, raising=False)
    assert skript.main() == 1
    utdata = capsys.readouterr()
    assert utdata.out == ""
    assert utdata.err.startswith("agenttoken: ")


def test_utdata_for_api_ar_bara_token() -> None:
    assert skript.utdata("ghs_prov", []) == "ghs_prov"


def test_utdata_for_git_har_anvandarnamnet_som_github_kraver() -> None:
    """Nonos proxy gör basic auth av texten, och GitHub vill ha `x-access-token` som namn."""
    assert skript.utdata("ghs_prov", ["--git"]) == "x-access-token:ghs_prov"


SYSTEMETS_PYTHON = Path("/usr/bin/python3")


@pytest.mark.skipif(not SYSTEMETS_PYTHON.exists(), reason="datorn saknar /usr/bin/python3")
def test_skriptet_gar_att_kora_med_datorns_egen_python() -> None:
    """Nonos proxy kör skriptet med datorns `python3`, som på macOS är Python 3.9."""
    skriptfil = Path(__file__).resolve().parents[2] / "scripts" / "agenttoken.py"
    svar = subprocess.run(
        (str(SYSTEMETS_PYTHON), str(skriptfil)),
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin"},
    )
    assert svar.returncode == 1
    assert svar.stderr.startswith("agenttoken: ")
