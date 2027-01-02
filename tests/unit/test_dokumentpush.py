"""Skriptet som avgör om en push bara ändrar dokument sedan PR:ens senaste gröna commit (T466,
spec 002 US1 scenario 11–13, research R66 punkt 3).

Testerna kör skriptets `main` i samma process, med svaren från `gh` och `git` ersatta. Att hela CI
följer svaret prövas i `test_push_med_bara_dokument.py`.
"""

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "scripts"))

import pytest  # noqa: E402

import dokumentpush as skript  # noqa: E402

Data = dict[str, Any]

# PR:ens commits, den senaste först. Den äldsta ändrade kod och är grön.
NU, MITTEN, GRON = "c" * 40, "b" * 40, "a" * 40
MAIN = "0" * 40
DEN_HAR_KORNINGEN, MITTENS_KORNING, DEN_GRONA_KORNINGEN = 903, 902, 901
ETT_DOKUMENT = "docs/drift.md"
INFRA = "Syntes av infrastrukturen"
MILJON = {
    "GITHUB_REPOSITORY": "exempel/repo",
    "GITHUB_SERVER_URL": "https://github.com",
    "GITHUB_HEAD_REF": "gren",
    "GITHUB_RUN_ID": str(DEN_HAR_KORNINGEN),
    "GITHUB_RUN_ATTEMPT": "1",
    "PR": "272",
}


def _jobben(*, rott: str = "", korde_allt: bool = True) -> list[Data]:
    """De krävda jobben i en körning, där jobbet `rott` har fallerat."""
    steget = {
        "name": skript.STEGET_NAR_ALLT_KORS,
        "conclusion": "success" if korde_allt else "skipped",
    }
    return [
        {"name": namn, "conclusion": "failure" if namn == rott else "success", "steps": [steget]}
        for namn in sorted(skript.KRAVDA_JOBB)
    ]


def _korning(korningens_id: int, commit: str) -> Data:
    return {"id": korningens_id, "head_sha": commit}


@dataclass
class Laget:
    """Svaren från `git` och `gh`. Från början är `GRON` grön, och två pushar med bara dokument
    har kommit efter den."""

    historiken: list[str] = field(
        default_factory=lambda: [f"{NU} {MITTEN}", f"{MITTEN} {GRON}", f"{GRON} {MAIN}"]
    )
    andrade: list[str] = field(default_factory=lambda: [ETT_DOKUMENT])
    publicerade: list[str] | None = None
    korningar: list[Data] = field(
        default_factory=lambda: [
            _korning(DEN_HAR_KORNINGEN, NU),
            _korning(MITTENS_KORNING, MITTEN),
            _korning(DEN_GRONA_KORNINGEN, GRON),
        ]
    )
    jobben: dict[int, list[Data]] = field(
        default_factory=lambda: {
            MITTENS_KORNING: _jobben(korde_allt=False),
            DEN_GRONA_KORNINGEN: _jobben(),
        }
    )
    artefakterna: list[Data] = field(
        default_factory=lambda: [
            {"name": "matt", "expired": False},
            {"name": "granskning-efter", "expired": False},
        ]
    )
    felet: Exception | None = None
    githubs_svar: str | None = None

    def kor(self, kommando: tuple[str, ...], **_: Any) -> subprocess.CompletedProcess[str]:
        """I stället för `subprocess.run`."""
        svar = self._github(kommando[2]) if kommando[0] == "gh" else self._git(kommando)
        return subprocess.CompletedProcess(kommando, 0, svar, "")

    def _git(self, kommando: tuple[str, ...]) -> str:
        if kommando[1] == "ls-tree":
            return self._publicerade(kommando)
        return {
            "rev-list": "\n".join(self.historiken),
            "diff": "".join(f"{fil}\0" for fil in self.andrade),
        }[kommando[1]]

    def _publicerade(self, kommando: tuple[str, ...]) -> str:
        if self.publicerade is None:
            raise subprocess.CalledProcessError(128, kommando)
        return "\n".join(self.publicerade)

    def _github(self, adressen: str) -> str:
        if self.felet is not None:
            raise self.felet
        if self.githubs_svar is not None:
            return self.githubs_svar
        vagen = urlsplit(adressen)
        if vagen.path.endswith("/ci.yml/runs"):
            assert parse_qs(vagen.query)["event"] == ["pull_request"]
            return json.dumps({"workflow_runs": self.korningar})
        if vagen.path.endswith("/artifacts"):
            return json.dumps({"artifacts": self.artefakterna})
        korningens_id = int(vagen.path.split("/runs/")[1].split("/")[0])
        return json.dumps({"jobs": self.jobben[korningens_id]})


@dataclass
class Provet:
    """Läget och det som skriptet skriver."""

    laget: Laget
    capsys: pytest.CaptureFixture[str]

    def svaret(self) -> dict[str, str]:
        """Raderna på standard ut. Tomt betyder att allt körs."""
        skript.main()
        ut = self.capsys.readouterr().out
        return dict(rad.split("=", 1) for rad in ut.splitlines())

    def skalet_till_allt(self) -> str:
        """Skälet på standard fel, när inget skrevs på standard ut."""
        skript.main()
        skrivet = self.capsys.readouterr()
        assert skrivet.out == ""
        return skrivet.err


@pytest.fixture
def provet(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> Provet:
    laget = Laget()
    for namn, varde in MILJON.items():
        monkeypatch.setenv(namn, varde)
    monkeypatch.setattr(skript.subprocess, "run", laget.kor)
    return Provet(laget, capsys)


# --- Bara dokument har ändrats ----------------------------------------------------------


def test_svaret_pekar_pa_den_grona_commiten_och_dess_korning(provet: Provet) -> None:
    """Körningen i mitten körde bara kontrollerna för dokument, så den räknas inte."""
    svaret = provet.svaret()

    assert svaret["korning"] == str(DEN_GRONA_KORNINGEN)
    assert GRON in svaret["sammanfattning"]
    assert (
        f"https://github.com/exempel/repo/actions/runs/{DEN_GRONA_KORNINGEN}"
        in (svaret["sammanfattning"])
    )


def test_den_senaste_av_tva_grona_commits_valjs(provet: Provet) -> None:
    provet.laget.jobben[MITTENS_KORNING] = _jobben()

    assert provet.svaret()["korning"] == str(MITTENS_KORNING)


def test_en_commit_utan_korning_hoppas_over(provet: Provet) -> None:
    del provet.laget.korningar[1]

    assert provet.svaret()["korning"] == str(DEN_GRONA_KORNINGEN)


def test_en_rod_korning_med_bara_dokumentkontrollerna_hindrar_inte(provet: Provet) -> None:
    rott = "Lint, typkontroll, arkitektur och tester"
    provet.laget.jobben[MITTENS_KORNING] = _jobben(rott=rott, korde_allt=False)

    assert provet.svaret()["korning"] == str(DEN_GRONA_KORNINGEN)


@pytest.mark.parametrize(
    ("publicerade", "finns"),
    [
        (None, "false"),
        ([], "false"),
        (["pr-272/fffffff"], "false"),
        ([f"pr-272/{GRON[:7]}"], "true"),
        ([f"pr-272/{MITTEN[:7]}"], "true"),
    ],
    ids=["grenen saknas", "inget", "en äldre commit", "den gröna", "en senare"],
)
def test_svaret_sager_om_underlaget_redan_ar_publicerat(
    provet: Provet, publicerade: list[str] | None, finns: str
) -> None:
    provet.laget.publicerade = publicerade

    assert provet.svaret()["underlaget-finns"] == finns


# --- Allt ska köras ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "andrade",
    [[], ["src/djpiggvar/__init__.py"], [ETT_DOKUMENT, "docs/matt/historik.json"]],
    ids=["ingen fil", "kod", "dokument och JSON"],
)
def test_allt_kors_nar_inte_bara_dokument_har_andrats(provet: Provet, andrade: list[str]) -> None:
    provet.laget.andrade = andrade

    assert "Allt körs" in provet.skalet_till_allt()


def test_skalet_namner_filen_som_inte_ar_ett_dokument(provet: Provet) -> None:
    provet.laget.andrade = [ETT_DOKUMENT, "docs/matt/historik.json"]

    assert "docs/matt/historik.json" in provet.skalet_till_allt()


def test_allt_kors_nar_pr_en_saknar_commits(provet: Provet) -> None:
    provet.laget.historiken = []

    assert "Allt körs" in provet.skalet_till_allt()


def test_allt_kors_nar_samma_commit_redan_har_korts(provet: Provet) -> None:
    provet.laget.korningar.append(_korning(900, NU))

    assert "Allt körs" in provet.skalet_till_allt()


@pytest.mark.parametrize("rott", sorted(skript.KRAVDA_JOBB))
def test_allt_kors_nar_den_enda_korningen_av_allt_ar_rod(provet: Provet, rott: str) -> None:
    provet.laget.jobben[DEN_GRONA_KORNINGEN] = _jobben(rott=rott)

    assert "Allt körs" in provet.skalet_till_allt()


def test_allt_kors_nar_den_grona_commiten_ligger_fore_en_merge(provet: Provet) -> None:
    provet.laget.historiken[1] = f"{MITTEN} {GRON} {MAIN}"

    assert "Allt körs" in provet.skalet_till_allt()


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_en_senare_rod_korning_av_allt_ger_allt(provet: Provet) -> None:
    """Research R66 punkt 3.11."""
    provet.laget.jobben[MITTENS_KORNING] = _jobben(rott=INFRA)

    assert "Allt körs" in provet.skalet_till_allt()


@pytest.mark.scenario("002", "us1_s13")
def test_002_us1_s13_en_omstartad_korning_ger_allt(
    provet: Provet, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")

    assert "Allt körs" in provet.skalet_till_allt()


@pytest.mark.parametrize(
    "felet",
    [subprocess.CalledProcessError(1, "gh"), subprocess.TimeoutExpired("gh", 60)],
    ids=["fel", "tidsgräns"],
)
def test_allt_kors_nar_github_inte_svarar(provet: Provet, felet: Exception) -> None:
    provet.laget.felet = felet

    assert "Allt körs" in provet.skalet_till_allt()


@pytest.mark.parametrize("svar", ["<html>", "{}"], ids=["inte JSON", "fält saknas"])
def test_allt_kors_nar_svaret_inte_gar_att_tolka(provet: Provet, svar: str) -> None:
    provet.laget.githubs_svar = svar

    assert "Allt körs" in provet.skalet_till_allt()


# --- Vad som är ett dokument ------------------------------------------------------------


@pytest.mark.parametrize(
    ("fil", "dokument"),
    [
        ("CLAUDE.md", True),
        ("docs/doman/ordlista.md", True),
        ("specs/002-arbetssatt/tasks.md", True),
        ("specs/001-webbplats-pris-bokning/contracts/prisregler.schema.json", False),
        ("cms/CLAUDE.md", False),
        ("README.md", False),
        (".claude/skills/granska-pr/SKILL.md", False),
        ("content/docs/sida.md", False),
    ],
)
def test_dokument_ar_md_i_specs_och_docs_och_claude_md_i_roten(fil: str, dokument: bool) -> None:
    assert skript.ar_dokument(fil) is dokument
