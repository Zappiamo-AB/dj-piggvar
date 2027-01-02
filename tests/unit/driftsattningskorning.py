"""Kör ett helt jobb i `deploy.yml` eller `publicera.yml` med låtsade kommandon (T382, T409).

Bygger på `arbetsflodeskorning.py`, men prövar också stegens `if:` och `continue-on-error`, och
kör stegen i repots egna actions. Efter ett steg som fallerar körs bara steg vars villkor har en
statusfunktion som är sann, till exempel `failure()`, som i GitHub Actions. Andra actions körs
inte, men inloggningen i AWS noteras, så att de låtsade kommandona vet om jobbet är inloggat.

De låtsade kommandona står i `latsade_kommandon.py`. Övriga skalskript i `scripts/` är repots
egna, så att ett steg kan lägga sina kommandon i ett skript.
"""

import json
import sys
from dataclasses import asdict, dataclass, field, replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

ROT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROT / "tests" / "unit"))

import arbetsfloden  # noqa: E402
import latsade_kommandon  # noqa: E402
import uttryck  # noqa: E402
from arbetsflodeskorning import Data, Jobbkorning, Verkstad, skapa_verkstad  # noqa: E402

RESERVENS_BUCKET = "exempel-reserv"
KOMMANDONA = ("aws", "npx", "npm", "uv")
SKRIPTEN = ("bygg_med_reserv.sh", "synka_sajt.sh", "paketera_lambda.sh")
LATSAT_KOMMANDO = f"""#!{{python}}
import sys
sys.path.insert(0, {str(ROT / "tests" / "unit")!r})
import latsade_kommandon
sys.exit(latsade_kommandon.kor("{{namn}}"))
"""
LOGGA_IN = "aws-actions/configure-aws-credentials@"
STATUSFUNKTIONERNA = ("always()", "cancelled()", "failure()", "success()")
GITHUB = {
    "run_id": "1234567",
    "server_url": "https://github.com",
    "repository": "exempel/repo",
    "ref": "refs/heads/main",
    "event_name": "push",
}
VARIABLERNA = {
    "AWS_ROLE_ARN": "arn:aws:iam::111111111111:role/exempel",
    "SANITY_PROJEKT_ID_TEST": "projekt-test",
    "SANITY_PROJEKT_ID_PRODUKTION": "projekt-produktion",
    "PUBLICERING_MOTTAGARE_TEST": "test@exempel.se",
    "PUBLICERING_MOTTAGARE": "produktion@exempel.se",
}


@dataclass(frozen=True)
class Plan:
    """Det som ska hända i körningen, se `latsade_kommandon.py`."""

    kallan: str = "sanity"
    reservens_bucket: str = RESERVENS_BUCKET
    reserven_finns: bool = True
    fallerar: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Handelse:
    """Ett anrop till ett låtsat kommando."""

    namn: str
    argument: list[str]
    projekt_id: str
    mottagare: str
    filen_finns: bool

    def text(self) -> str:
        return " ".join([self.namn, *self.argument])


@dataclass(frozen=True)
class Resultat:
    """Jobbets utfall: om det lyckades, dess `outputs` och anropen i ordning."""

    lyckades: bool
    utdata: dict[str, str]
    handelser: list[Handelse]

    def med(self, *texter: str) -> list[Handelse]:
        """Anropen som innehåller alla texterna."""
        return [h for h in self.handelser if all(text in h.text() for text in texter)]

    def platsen(self, *texter: str) -> int:
        """Platsen för det första anropet som innehåller alla texterna."""
        traffar = self.med(*texter)
        assert traffar, f"jobbet körde inget med {texter!r}"
        return self.handelser.index(traffar[0])

    def sparade_reserver(self) -> list[Handelse]:
        """Uppladdningarna av svaren från Sanity."""
        return [
            h
            for h in self.med("aws", "sanity-svaret.json")
            if latsade_kommandon.ar_uppladdning(h.argument)
        ]


def _status(misslyckat: bool, avbruten: bool) -> dict[str, bool]:
    return {
        "always": True,
        "cancelled": avbruten,
        "failure": misslyckat,
        "success": not (misslyckat or avbruten),
    }


def villkoret_galler(
    niva: Data, kontext: Data, *, misslyckat: bool, avbruten: bool = False
) -> bool:
    """Om jobbet eller steget körs. Ett villkor utan statusfunktion kräver också att inget har
    misslyckats och att körningen inte har avbrutits."""
    villkor = str(niva.get("if", "")).strip().removeprefix("${{").removesuffix("}}").strip()
    allt_har_lyckats = not (misslyckat or avbruten)
    har_statusfunktion = any(funktion in villkor for funktion in STATUSFUNKTIONERNA)
    if not allt_har_lyckats and not har_statusfunktion:
        return False
    med_status = {**kontext, "funktioner": _status(misslyckat, avbruten)}
    return not villkor or uttryck.berakna(villkor, med_status) not in ("", False)


@dataclass
class Driftsattningsjobb(Jobbkorning):
    """Ett jobb där stegens villkor prövas och repots egna actions körs."""

    misslyckat: bool = field(default=False)

    def kor(self) -> bool:
        """Kör jobbets steg. Sant om inget steg har fällt jobbet."""
        self.kontext.update(steps={}, env={}, runner={"temp": str(self.verkstad.runner)})
        for niva in (self.flodet, self.jobbet):
            self.kontext["env"].update(self._ifylld_env(niva))
        for steg in self.jobbet["steps"]:
            self._prova_steget(steg)
        return not self.misslyckat

    def _prova_steget(self, steg: Data) -> None:
        if not villkoret_galler(steg, self.kontext, misslyckat=self.misslyckat):
            self._spara_utfallet(steg, "skipped")
            return
        lyckades = self._kor_stegets_delar(steg)
        self._spara_utfallet(steg, "success" if lyckades else "failure")
        if not lyckades and not steg.get("continue-on-error"):
            self.misslyckat = True

    def _kor_stegets_delar(self, steg: Data) -> bool:
        if arbetsfloden.ar_egen_action(steg):
            return all(self._kor_om_villkoret_galler(d) for d in arbetsfloden.skriv_ut(steg))
        if str(steg.get("uses", "")).startswith(LOGGA_IN):
            (self.verkstad.runner / latsade_kommandon.INLOGGAD).touch()
        return "run" not in steg or self._kor_steget(steg)

    def _kor_om_villkoret_galler(self, steg: Data) -> bool:
        if not villkoret_galler(steg, self.kontext, misslyckat=False):
            return True
        return self._kor_steget(steg)

    def _spara_utfallet(self, steg: Data, utfallet: str) -> None:
        sparat = self.kontext["steps"].setdefault(steg.get("id", ""), {})
        sparat["outcome"] = utfallet


@cache
def _de_latsade() -> TemporaryDirectory[str]:
    """Katalogen med de låtsade kommandona, som alla körningar delar. De läser planen i runnerns
    katalog, `RUNNER_TEMP`. Katalogen tas bort när testerna är klara."""
    katalog = TemporaryDirectory()
    for namn in (*KOMMANDONA, *SKRIPTEN):
        fil = Path(katalog.name) / namn
        fil.write_text(LATSAT_KOMMANDO.format(python=sys.executable, namn=namn), encoding="utf-8")
        fil.chmod(0o755)
    return katalog


def _lagg_till_skripten(verkstad: Verkstad) -> None:
    """Repots skalskript, där `SKRIPTEN` byts mot de låtsade."""
    katalogen = verkstad.arbetskatalog / "scripts"
    katalogen.mkdir()
    repots = [s for s in (ROT / "scripts").glob("*.sh") if s.name not in SKRIPTEN]
    latsade = [verkstad.kommandon / namn for namn in SKRIPTEN]
    for skript in (*repots, *latsade):
        (katalogen / skript.name).symlink_to(skript)


def _bygg_verkstaden(rot: Path, plan: Plan) -> Verkstad:
    verkstad = replace(skapa_verkstad(rot), kommandon=Path(_de_latsade().name))
    (verkstad.arbetskatalog / "infra").mkdir()
    _lagg_till_skripten(verkstad)
    (verkstad.runner / latsade_kommandon.PLANEN).write_text(
        json.dumps(asdict(plan)), encoding="utf-8"
    )
    return verkstad


def _handelserna(verkstad: Verkstad) -> list[Handelse]:
    fil = verkstad.runner / latsade_kommandon.HANDELSERNA
    rader = fil.read_text(encoding="utf-8").splitlines() if fil.is_file() else []
    return [Handelse(**json.loads(rad)) for rad in rader]


@dataclass(frozen=True)
class Jobb:
    """Ett jobb i arbetsflödet `fil`."""

    fil: Path
    namn: str

    def data(self) -> Data:
        jobben = arbetsfloden.jobben(self.fil)
        assert self.namn in jobben, f"{self.fil.name} har inget jobb {self.namn}: {list(jobben)}"
        return jobben[self.namn]


def kor_jobbet(jobb: Jobb, rot: Path, *, plan: Plan, **kontext: Any) -> Resultat:
    """Kör jobbet i en ny verkstad i katalogen `rot`."""
    data = jobb.data()
    rot.mkdir(parents=True, exist_ok=True)
    verkstad = _bygg_verkstaden(rot, plan)
    hela = {"github": GITHUB, "vars": VARIABLERNA, **kontext}
    korningen = Driftsattningsjobb(arbetsfloden.las_yaml(jobb.fil), data, hela, verkstad)
    lyckades = korningen.kor()
    utdata = {
        nyckel: uttryck.fyll_i(varde, korningen.kontext)
        for nyckel, varde in (data.get("outputs") or {}).items()
    }
    return Resultat(lyckades, utdata, _handelserna(verkstad))
