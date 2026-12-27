"""Skickar felmejlet när en publicering stoppas (T115, US4-5, FR-029, research R19 punkt 5).

`publicera.yml` kör skriptet när ett steg har fallerat:

    uv run python scripts/publiceringsfel.py --steg "Sajttester"

Mejlet går till adresserna i miljövariabeln `PUBLICERING_MOTTAGARE`, åtskilda med
kommatecken, från `epost` i `config/foretag.toml`. Det säger vad som är fel: innehållsfelet i
`build/innehallsfel.txt` (dokumentets namn och fältets etikett), som bygget skriver vid ett fel
i innehållet, och annars vilket steg som fallerade. Med `--driftsattningen` säger mejlet i
stället att kontrollerna gick igenom men att sajten kan vara delvis uppdaterad. Länken till
körningen byggs av GitHubs miljövariabler `GITHUB_SERVER_URL`, `GITHUB_REPOSITORY` och
`GITHUB_RUN_ID`. Texterna står i `content/sv/ui.toml`, avsnittet `[publiceringsfel]`.

`build/innehallsfel.txt` läses från arbetskatalogen, som i arbetsflödet är repots rot.
"""

import argparse
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

import boto3

ROT = Path(__file__).resolve().parents[1]
TEXTERNA = ROT / "content" / "sv" / "ui.toml"
FORETAGET = ROT / "config" / "foretag.toml"
INNEHALLSFELET = Path("build") / "innehallsfel.txt"
REGION = "eu-north-1"


def _las_toml(fil: Path) -> dict[str, Any]:
    with fil.open("rb") as innehall:
        return tomllib.load(innehall)


def _mottagarna() -> list[str]:
    adresser = os.environ.get("PUBLICERING_MOTTAGARE", "").split(",")
    return [adress.strip() for adress in adresser if adress.strip()]


def _korningen() -> str:
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repot = os.environ.get("GITHUB_REPOSITORY", "")
    korning = os.environ.get("GITHUB_RUN_ID", "")
    return f"{server}/{repot}/actions/runs/{korning}"


def _vad_som_ar_fel(texter: dict[str, str], steg: str) -> str:
    """Innehållsfelet från bygget, eller vilket steg som fallerade."""
    if not INNEHALLSFELET.is_file():
        return texter["steg"].format(steg=steg)
    felet = INNEHALLSFELET.read_text(encoding="utf-8").strip()
    return "\n\n".join([texter["innehallsfel"], felet, texter["atgard"]])


def _stycken_for_kontrollerna(texter: dict[str, str], varumarke: str, steg: str) -> list[str]:
    """En kontroll fallerade, så inget ändrades på sajten."""
    return [texter["inledning"].format(varumarke=varumarke), _vad_som_ar_fel(texter, steg)]


def mejlets_text(
    texter: dict[str, str], varumarke: str, steg: str, *, driftsattningen: bool = False
) -> str:
    """Brödtexten. Fallerade driftsättningen kan sajten vara delvis uppdaterad."""
    if driftsattningen:
        stycken = [texter["driftsattning"].format(varumarke=varumarke)]
    else:
        stycken = _stycken_for_kontrollerna(texter, varumarke, steg)
    stycken.append(texter["korningen"].format(lank=_korningen()))
    return "\n\n".join(stycken) + "\n"


def _amnet(texter: dict[str, str], *, driftsattningen: bool) -> str:
    return texter["amne_driftsattning"] if driftsattningen else texter["amne"]


def _skicka(avsandare: str, mottagare: list[str], amne: str, text: str) -> None:
    klient = boto3.client("sesv2", region_name=REGION)
    klient.send_email(
        FromEmailAddress=avsandare,
        Destination={"ToAddresses": mottagare},
        Content={
            "Simple": {
                "Subject": {"Data": amne, "Charset": "UTF-8"},
                "Body": {"Text": {"Data": text, "Charset": "UTF-8"}},
            }
        },
    )


def main(argument: list[str] | None = None) -> int:
    tolk = argparse.ArgumentParser(description="Skicka felmejlet när en publicering stoppas.")
    tolk.add_argument("--steg", required=True, help="Steget i publicera.yml som fallerade")
    tolk.add_argument(
        "--driftsattningen",
        action="store_true",
        help="Driftsättningen fallerade, så sajten kan vara delvis uppdaterad",
    )
    valen = tolk.parse_args(argument)
    mottagare = _mottagarna()
    if not mottagare:
        print("::error::PUBLICERING_MOTTAGARE saknas, så inget felmejl skickades.")
        return 1
    texter = _las_toml(TEXTERNA)["publiceringsfel"]
    foretaget = _las_toml(FORETAGET)
    varumarke = str(foretaget["varumarke"])
    text = mejlets_text(texter, varumarke, valen.steg, driftsattningen=valen.driftsattningen)
    amne = _amnet(texter, driftsattningen=valen.driftsattningen)
    _skicka(str(foretaget["epost"]), mottagare, amne, text)
    print(f"Skickade felmejlet till {len(mottagare)} mottagare.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
