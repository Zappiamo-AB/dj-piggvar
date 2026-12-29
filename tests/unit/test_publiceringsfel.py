"""`scripts/publiceringsfel.py` ger redigeraren och ägaren besked när en publicering stoppas
(T115, US4-5, FR-029, research R19 punkt 5).

`publicera.yml` kör skriptet när ett steg har fallerat. Skriptet skickar ett mejl på svenska
via SES:

- till adresserna i miljövariabeln `PUBLICERING_MOTTAGARE`, åtskilda med kommatecken, som
  arbetsflödet sätter från repo-variabeln `PUBLICERING_MOTTAGARE` eller, i testmiljön,
  `PUBLICERING_MOTTAGARE_TEST`,
- med innehållsfelet i `build/innehallsfel.txt` (sida och fält), som bygget skriver vid ett
  innehållsfel, och annars vilket steg som fallerade (`--steg`),
- med länk till körningen, från GitHubs miljövariabler `GITHUB_SERVER_URL`,
  `GITHUB_REPOSITORY` och `GITHUB_RUN_ID`,
- från `epost` i `config/foretag.toml`.

Fallerade ett kontrollsteg (bygget, sajttesterna eller Lighthouse) har inget ändrats på sajten,
och mejlet säger att den föregående versionen ligger kvar (`inledning` och `amne` i
`[publiceringsfel]` i content/sv/ui.toml). Fallerade driftsättningen kan sajten vara delvis
uppdaterad. Då anropas skriptet med `--driftsattningen`, och mejlet har texten `driftsattning`
i stället för inledningen och ett annat ämne än `amne` (agentgranskningen av cbb75f9 i #216).

En driftsättning av kod kan använda innehållsreserven, eller inget innehåll alls (T409, research
R61 punkt 3). Då anropas skriptet med `--reserv reserv` eller `--reserv ingen`, och mejlet har
ämnet `amne_reserv` eller `amne_ingen` och texten `reserv` eller `ingen` i stället för `amne` och
inledningen, och innehållsfelet eller steget som vanligt.

`build/innehallsfel.txt` läses från arbetskatalogen, som i arbetsflödet är repots rot.
Skriptet skapar SES-klienten med `boto3.client("sesv2")`, som testerna byter mot en klient
med en botocore-stubbe, så inget skickas.
"""

import email
import email.policy
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from email.utils import getaddresses, parseaddr
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.stub import Stubber

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import publiceringsfel as skript  # noqa: E402

MOTTAGARNA = ["redigerare@exempel.se", "agare@exempel.se"]
INNEHALLSFEL = "DJ:n 'DJ Stig': Presentation saknas."
STEGET = "Lighthouse på en sida per sidtyp"
KONTROLLSTEGEN = ["Bygget från Sanity", "Sajttester", "Lighthouse på en sida per sidtyp"]
DRIFTSATTNINGEN = "Driftsätt sajten"
VARUMARKE = "DJ Piggvar"
SERVER = "https://github.com"
REPOT = "Zappiamo-AB/dj-piggvar"
KORNINGENS_ID = "4711"
KORNINGEN = f"{SERVER}/{REPOT}/actions/runs/{KORNINGENS_ID}"


@dataclass(frozen=True)
class Mejl:
    avsandare: str
    mottagare: list[str]
    amne: str
    text: str


@dataclass
class LatsadSes:
    """SES-klienten med en stubbe, och parametrarna i varje anrop till `send_email`."""

    anrop: list[dict[str, Any]] = field(default_factory=list)

    def spara(self, params: dict[str, Any], **_: Any) -> None:
        self.anrop.append(params)

    def mejlet(self) -> Mejl:
        assert len(self.anrop) == 1, f"väntade ett mejl, fick {len(self.anrop)}"
        return _som_mejl(self.anrop[0])


def _raw_som_mejl(params: dict[str, Any]) -> Mejl:
    meddelande = email.message_from_bytes(
        params["Content"]["Raw"]["Data"], policy=email.policy.default
    )
    texten = meddelande.get_body(preferencelist=("plain",))
    assert texten is not None, "mejlet saknar en textdel"
    return Mejl(
        avsandare=str(meddelande["From"]),
        mottagare=[adress for _, adress in getaddresses(meddelande.get_all("To", []))],
        amne=str(meddelande["Subject"]),
        text=str(texten.get_content()),
    )


def _simple_som_mejl(params: dict[str, Any]) -> Mejl:
    innehall = params["Content"]["Simple"]
    return Mejl(
        avsandare=str(params["FromEmailAddress"]),
        mottagare=list(params["Destination"]["ToAddresses"]),
        amne=str(innehall["Subject"]["Data"]),
        text=str(innehall["Body"]["Text"]["Data"]),
    )


def _som_mejl(params: dict[str, Any]) -> Mejl:
    """Mejlet i anropet, oavsett om det skickas som `Simple` eller `Raw`."""
    if "Raw" in params["Content"]:
        return _raw_som_mejl(params)
    return _simple_som_mejl(params)


@pytest.fixture
def ses(monkeypatch: pytest.MonkeyPatch) -> Iterator[LatsadSes]:
    latsad = LatsadSes()
    klient = boto3.client("sesv2", region_name="eu-north-1")
    klient.meta.events.register("provide-client-params.sesv2.SendEmail", latsad.spara)
    with Stubber(klient) as stubbe:
        stubbe.add_response("send_email", {"MessageId": "publiceringsfel-1"})
        monkeypatch.setattr(boto3, "client", lambda *_, **__: klient)
        yield latsad


@pytest.fixture(autouse=True)
def miljon(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Arbetskatalogen och miljövariablerna som i en körning av publicera.yml."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PUBLICERING_MOTTAGARE", ", ".join(MOTTAGARNA))
    monkeypatch.setenv("GITHUB_SERVER_URL", SERVER)
    monkeypatch.setenv("GITHUB_REPOSITORY", REPOT)
    monkeypatch.setenv("GITHUB_RUN_ID", KORNINGENS_ID)
    return tmp_path


def _skriv_innehallsfel(katalog: Path) -> None:
    fil = katalog / "build" / "innehallsfel.txt"
    fil.parent.mkdir()
    fil.write_text(f"{INNEHALLSFEL}\n", encoding="utf-8")


def _foretagets_epost() -> str:
    with (ROT / "config" / "foretag.toml").open("rb") as fil:
        return str(tomllib.load(fil)["epost"])


def _skicka(ses: LatsadSes, *argument: str) -> Mejl:
    assert skript.main(list(argument) or ["--steg", STEGET]) == 0
    return ses.mejlet()


def _texterna() -> dict[str, str]:
    """Felmejlets texter i content/sv/ui.toml."""
    with (ROT / "content" / "sv" / "ui.toml").open("rb") as fil:
        texter: dict[str, str] = tomllib.load(fil)["publiceringsfel"]
    return texter


def _inledningen() -> str:
    """Meningen om att publiceringen stoppades innan något ändrades på sajten."""
    return _texterna()["inledning"].format(varumarke=VARUMARKE)


def _fel_i_driftsattningen(ses: LatsadSes) -> Mejl:
    return _skicka(ses, "--steg", DRIFTSATTNINGEN, "--driftsattningen")


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_gar_till_mottagarna_i_variabeln(ses: LatsadSes) -> None:
    assert sorted(_skicka(ses).mottagare) == sorted(MOTTAGARNA)


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_har_sida_och_falt_ur_innehallsfelet(ses: LatsadSes, miljon: Path) -> None:
    _skriv_innehallsfel(miljon)

    assert INNEHALLSFEL in _skicka(ses).text


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_utan_innehallsfel_sager_vilket_steg_som_fallerade(
    ses: LatsadSes,
) -> None:
    assert STEGET in _skicka(ses).text


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_lankar_till_korningen(ses: LatsadSes) -> None:
    assert KORNINGEN in _skicka(ses).text


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlet_skickas_fran_foretagets_adress(ses: LatsadSes) -> None:
    assert parseaddr(_skicka(ses).avsandare)[1] == _foretagets_epost()


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_felmejlets_amne_sager_att_publiceringen_stoppades(ses: LatsadSes) -> None:
    """Mejlet är på svenska, och ämnet använder ordlistans begrepp publicering."""
    assert "publicering" in _skicka(ses).amne.lower()


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("mottagare", ["", None], ids=["tom", "saknas"])
def test_us4_s5_utan_mottagare_skickas_inget_mejl_och_skriptet_fallerar(
    mottagare: str | None,
    ses: LatsadSes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Felet syns i körningen, i stället för att mejlet tyst uteblir."""
    if mottagare is None:
        monkeypatch.delenv("PUBLICERING_MOTTAGARE")
    else:
        monkeypatch.setenv("PUBLICERING_MOTTAGARE", mottagare)

    assert skript.main(["--steg", STEGET]) != 0

    assert ses.anrop == []
    assert "::error::" in capsys.readouterr().out


@pytest.mark.scenario("001", "us4_s5")
@pytest.mark.parametrize("steget", KONTROLLSTEGEN)
def test_us4_s5_fel_i_en_kontroll_sager_att_foregaende_version_ligger_kvar(
    steget: str, ses: LatsadSes
) -> None:
    mejlet = _skicka(ses, "--steg", steget)

    assert _inledningen() in mejlet.text
    assert mejlet.amne == _texterna()["amne"]


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_fel_i_driftsattningen_sager_inte_att_sajten_ar_orord(ses: LatsadSes) -> None:
    mejlet = _fel_i_driftsattningen(ses)

    assert _inledningen() not in mejlet.text
    assert mejlet.amne != _texterna()["amne"]


@pytest.mark.scenario("001", "us4_s5")
def test_us4_s5_fel_i_driftsattningen_har_en_egen_text(ses: LatsadSes) -> None:
    """Sajten kan vara delvis uppdaterad, och körningen behöver läsas."""
    mejlet = _fel_i_driftsattningen(ses)

    assert _texterna()["driftsattning"].format(varumarke=VARUMARKE) in mejlet.text
    assert KORNINGEN in mejlet.text


# --- Reserven vid en driftsättning (T409, research R61 punkt 3) ---

RESERVERNA = pytest.mark.parametrize("reserven", ["reserv", "ingen"])


def _driftsattningen_med(ses: LatsadSes, reserven: str) -> Mejl:
    return _skicka(ses, "--steg", STEGET, "--reserv", reserven)


@RESERVERNA
def test_felmejlet_sager_vilken_reserv_driftsattningen_anvande(
    reserven: str, ses: LatsadSes
) -> None:
    mejlet = _driftsattningen_med(ses, reserven)

    assert mejlet.amne == _texterna()[f"amne_{reserven}"]
    assert _texterna()[reserven].format(varumarke=VARUMARKE) in mejlet.text


@RESERVERNA
def test_felmejlet_om_reserven_sager_inte_att_inget_andrades(reserven: str, ses: LatsadSes) -> None:
    """Kodändringen, eller åtminstone servern, har driftsatts."""
    assert _inledningen() not in _driftsattningen_med(ses, reserven).text


@RESERVERNA
def test_felmejlet_om_reserven_har_innehallsfelet_och_korningen(
    reserven: str, ses: LatsadSes, miljon: Path
) -> None:
    _skriv_innehallsfel(miljon)

    mejlet = _driftsattningen_med(ses, reserven)

    assert INNEHALLSFEL in mejlet.text
    assert KORNINGEN in mejlet.text


@RESERVERNA
def test_felmejlet_om_reserven_utan_innehallsfel_sager_vilket_steg_som_fallerade(
    reserven: str, ses: LatsadSes
) -> None:
    assert STEGET in _driftsattningen_med(ses, reserven).text


def test_felmejlens_amnen_och_texter_skiljer_sig_at() -> None:
    texterna = _texterna()
    amnena = [texterna[f"amne{slut}"] for slut in ("", "_driftsattning", "_reserv", "_ingen")]
    inledningarna = [texterna[n] for n in ("inledning", "driftsattning", "reserv", "ingen")]

    assert len(set(amnena)) == len(amnena)
    assert len(set(inledningarna)) == len(inledningarna)
