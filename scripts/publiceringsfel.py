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

`deploy.yml` kör skriptet när en kodändring har driftsatts utan det senaste innehållet (T409,
research R61 punkt 3): med `--reserv reserv` när sajten byggdes från innehållsreserven, och med
`--reserv ingen` när bara servern driftsattes.

`build/innehallsfel.txt` läses från arbetskatalogen, som i arbetsflödet är repots rot.
"""

import argparse
import os
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import boto3

ROT = Path(__file__).resolve().parents[1]
TEXTERNA = ROT / "content" / "sv" / "ui.toml"
FORETAGET = ROT / "config" / "foretag.toml"
INNEHALLSFELET = Path("build") / "innehallsfel.txt"
REGION = "eu-north-1"


@dataclass(frozen=True)
class Laget:
    """Det som har hänt med sajten, med nycklarna till mejlets texter i `[publiceringsfel]`:
    ämnet, inledningen och texten om steget som fallerade när inget innehållsfel finns. Utan
    `steget` säger inledningen allt."""

    amne: str
    inledning: str
    steget: str | None


STOPPAD = "stoppad"
DRIFTSATTNINGEN = "driftsattningen"
LAGENA: Mapping[str, Laget] = {
    STOPPAD: Laget("amne", "inledning", "steg"),
    DRIFTSATTNINGEN: Laget("amne_driftsattning", "driftsattning", None),
    "reserv": Laget("amne_reserv", "reserv", "steg_reserv"),
    "ingen": Laget("amne_ingen", "ingen", "steg_reserv"),
}
"""En kontroll som fallerade innan något ändrades på sajten (`stoppad`), en driftsättning som
fallerade, och källorna `reserv` och `ingen` från `scripts/bygg_med_reserv.sh`."""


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


def _vad_som_ar_fel(texter: dict[str, str], textens_nyckel: str, steg: str) -> str:
    """Innehållsfelet från bygget, eller vilket steg som fallerade."""
    if not INNEHALLSFELET.is_file():
        return texter[textens_nyckel].format(steg=steg)
    felet = INNEHALLSFELET.read_text(encoding="utf-8").strip()
    return "\n\n".join([texter["innehallsfel"], felet, texter["atgard"]])


def mejlets_text(texter: dict[str, str], varumarke: str, laget: Laget, steg: str) -> str:
    """Brödtexten: vad som har hänt med sajten, vad som är fel och länken till körningen."""
    stycken = [texter[laget.inledning].format(varumarke=varumarke)]
    if laget.steget is not None:
        stycken.append(_vad_som_ar_fel(texter, laget.steget, steg))
    stycken.append(texter["korningen"].format(lank=_korningen()))
    return "\n\n".join(stycken) + "\n"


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


def _las_argumenten(argument: list[str] | None) -> argparse.Namespace:
    tolk = argparse.ArgumentParser(description="Skicka felmejlet när en publicering stoppas.")
    tolk.add_argument("--steg", required=True, help="Steget i arbetsflödet som fallerade")
    laget = tolk.add_mutually_exclusive_group()
    laget.add_argument(
        "--driftsattningen",
        dest="laget",
        action="store_const",
        const=DRIFTSATTNINGEN,
        help="Driftsättningen fallerade, så sajten kan vara delvis uppdaterad",
    )
    laget.add_argument(
        "--reserv",
        dest="laget",
        choices=["reserv", "ingen"],
        help="Koden är driftsatt med innehållsreserven, eller utan att sidorna uppdaterades",
    )
    tolk.set_defaults(laget=STOPPAD)
    return tolk.parse_args(argument)


def main(argument: list[str] | None = None) -> int:
    valen = _las_argumenten(argument)
    mottagare = _mottagarna()
    if not mottagare:
        print("::error::PUBLICERING_MOTTAGARE saknas, så inget felmejl skickades.")
        return 1
    texter = _las_toml(TEXTERNA)["publiceringsfel"]
    foretaget = _las_toml(FORETAGET)
    varumarke = str(foretaget["varumarke"])
    laget = LAGENA[valen.laget]
    text = mejlets_text(texter, varumarke, laget, valen.steg)
    _skicka(str(foretaget["epost"]), mottagare, texter[laget.amne], text)
    print(f"Skickade felmejlet till {len(mottagare)} mottagare.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
