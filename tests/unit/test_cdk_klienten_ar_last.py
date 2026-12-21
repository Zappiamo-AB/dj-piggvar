"""CDK-klienten och Lambdans beroenden är låsta (T313, research R45 punkt 2).

`npx --yes aws-cdk@2` hämtade den senaste klienten från npm vid varje driftsättning, i ett
jobb som är inloggat i AWS. `aws-cdk` är i stället ett utvecklingsberoende med exakt version,
låst med kontrollsumma i `package-lock.json`, och körs med `npx --no-install cdk`.
`scripts/paketera_lambda.sh` behåller hasharna från `uv.lock`, så att `uv pip install`
kontrollerar varje paket som hamnar i Lambdan.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROT = Path(__file__).resolve().parents[2]
ARBETSFLODEN = ROT / ".github" / "workflows"
DEPLOY = ARBETSFLODEN / "deploy.yml"
CI = ARBETSFLODEN / "ci.yml"
MAKEFILE = ROT / "Makefile"
PAKETERINGEN = ROT / "scripts" / "paketera_lambda.sh"

EXAKT_VERSION = re.compile(r"\d+\.\d+\.\d+")
# En rad som kör CDK-klienten: `npx … synth` eller `npx … deploy`.
CDK_KORNING = re.compile(r"\bnpx\b.*\s(?:synth|deploy)\b")
UTAN_HAMTNING = "npx --no-install cdk "
NAMNER_CDK = re.compile(r"\bcdk\b")


def _json(namn: str) -> dict[str, Any]:
    return json.loads((ROT / namn).read_text(encoding="utf-8"))


def _versionen_i_package_json() -> str:
    return str(_json("package.json")["devDependencies"].get("aws-cdk", ""))


def _posten_i_lasfilen() -> dict[str, Any]:
    return _json("package-lock.json")["packages"].get("node_modules/aws-cdk", {})


def cdk_korningarna(fil: Path) -> list[str]:
    """Raderna i filen som kör CDK-klienten, utan indrag."""
    raderna = fil.read_text(encoding="utf-8").splitlines()
    return [rad.strip() for rad in raderna if CDK_KORNING.search(rad)]


def korningar_som_kan_hamta_klienten(fil: Path) -> list[str]:
    return [rad for rad in cdk_korningarna(fil) if UTAN_HAMTNING not in rad]


def _saknar_npm_ci_fore_cdk(korningarna: list[str]) -> bool:
    """Sant om jobbet kör CDK-klienten utan att först ha kört `npm ci`."""
    fore_cdk: list[str] = []
    for korning in korningarna:
        if NAMNER_CDK.search(korning):
            return not any("npm ci" in tidigare for tidigare in fore_cdk)
        fore_cdk.append(korning)
    return False


def _jobbets_korningar(jobb: dict[str, Any]) -> list[str]:
    return [str(steg.get("run", "")) for steg in jobb.get("steps", [])]


def jobb_som_kor_cdk_utan_npm_ci(fil: Path) -> list[str]:
    """Namnen på jobben där `npx --no-install cdk` skulle sakna `node_modules`."""
    flodet = yaml.safe_load(fil.read_text(encoding="utf-8"))
    return [
        namn
        for namn, jobb in flodet["jobs"].items()
        if _saknar_npm_ci_fore_cdk(_jobbets_korningar(jobb))
    ]


def _rader_utan_kommentarer(fil: Path) -> list[str]:
    raderna = fil.read_text(encoding="utf-8").splitlines()
    return [rad for rad in raderna if not rad.lstrip().startswith("#")]


def test_aws_cdk_ar_ett_utvecklingsberoende_med_exakt_version() -> None:
    assert EXAKT_VERSION.fullmatch(_versionen_i_package_json())


def test_lasfilen_har_samma_version_av_aws_cdk_som_package_json() -> None:
    assert _posten_i_lasfilen().get("version") == _versionen_i_package_json()


def test_lasfilen_har_en_kontrollsumma_for_aws_cdk() -> None:
    assert str(_posten_i_lasfilen().get("integrity", "")).startswith("sha512-")


@pytest.mark.parametrize("fil", [DEPLOY, CI, MAKEFILE], ids=lambda fil: fil.name)
def test_filen_kor_cdk_klienten(fil: Path) -> None:
    assert cdk_korningarna(fil)


@pytest.mark.parametrize("fil", [DEPLOY, CI, MAKEFILE], ids=lambda fil: fil.name)
def test_cdk_klienten_hamtas_inte_fran_registret(fil: Path) -> None:
    assert korningar_som_kan_hamta_klienten(fil) == []


@pytest.mark.parametrize("fil", [DEPLOY, CI], ids=lambda fil: fil.name)
def test_jobbet_installerar_node_modules_innan_det_kor_cdk(fil: Path) -> None:
    assert jobb_som_kor_cdk_utan_npm_ci(fil) == []


def test_paketeringen_behaller_hasharna_fran_uv_lock() -> None:
    assert [rad for rad in _rader_utan_kommentarer(PAKETERINGEN) if "--no-hashes" in rad] == []


@pytest.mark.parametrize(
    "rad",
    [
        "          npx --yes aws-cdk@2 deploy DjPiggvarApi DjPiggvarSite",
        '\tcd infra && npx --yes aws-cdk@2 synth --app "uv run python app.py" --quiet',
        "        run: npx --yes cdk synth --quiet",
        "        run: npx --no-install aws-cdk@2 synth --quiet",
    ],
)
def test_kontrollen_hittar_en_korning_som_kan_hamta_klienten(tmp_path: Path, rad: str) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"{rad}\n", encoding="utf-8")

    assert korningar_som_kan_hamta_klienten(fil) == [rad.strip()]


@pytest.mark.parametrize(
    "rad",
    [
        "          npx --no-install cdk deploy DjPiggvarApi DjPiggvarSite",
        '\tcd infra && npx --no-install cdk synth --app "uv run python app.py" --quiet',
        "\tnpx --yes @lhci/cli@0.14.0 autorun",
        "synth:  ## cdk synth för alla stackar",
    ],
)
def test_kontrollen_godkanner_den_lasta_klienten_och_andra_rader(tmp_path: Path, rad: str) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(f"{rad}\n", encoding="utf-8")

    assert korningar_som_kan_hamta_klienten(fil) == []


def test_kontrollen_hittar_ett_jobb_som_kor_cdk_utan_npm_ci(tmp_path: Path) -> None:
    fil = tmp_path / "flode.yml"
    fil.write_text(
        "jobs:\n"
        "  utan:\n"
        "    steps:\n"
        "      - run: npx --no-install cdk synth\n"
        "      - run: npm ci\n"
        "  med:\n"
        "    steps:\n"
        "      - run: npm ci\n"
        "      - run: npx --no-install cdk synth\n"
        "  annat:\n"
        "    steps:\n"
        "      - run: make test\n",
        encoding="utf-8",
    )

    assert jobb_som_kor_cdk_utan_npm_ci(fil) == ["utan"]
