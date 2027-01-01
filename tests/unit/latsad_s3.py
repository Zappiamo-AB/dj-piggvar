"""En låtsad `aws` med en bucket och en distribution, för testerna av driftsättningen (T445).

`sajtdriftsattning.py` lägger den först i `PATH`, så att de riktiga skripten kan köras utan nät.
Bucketen ligger i en fil, och testet läser efteråt vilka objekt den har, med metadata och
`Cache-Control`, och i vilken ordning de skrevs. Testet säger vad som ska nekas. Kommandona:

- `s3 sync` från en katalog, `s3 cp` till och från bucketen (också `-` och `--recursive`) och
  `s3 rm`,
- `s3api get-object`, `put-object`, `head-object`, `delete-object` och `list-objects-v2`,
- `cloudfront create-invalidation` och `cloudfront wait`.

Felen har samma text och utgångskod som AWS CLI. Andra kommandon fallerar, till exempel
`cloudfront-keyvaluestore`, som inte ingår i CloudFronts plan Free (research R63).
"""

import json
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import jmespath

LYCKAT = 0
FEL_I_S3 = 1
OKANT_KOMMANDO = 252
FEL_FRAN_TJANSTEN = 254
SAKNAS = "NoSuchKey"
# Felets kod i GetObject, med statusen och texten som HeadObject ger för samma fel.
STATUSEN = {
    SAKNAS: ("404", "Not Found"),
    "AccessDenied": ("403", "Forbidden"),
    "SlowDown": ("503", "Service Unavailable"),
}
FLAGGOR_UTAN_VARDE = {
    "--delete",
    "--recursive",
    "--quiet",
    "--only-show-errors",
    "--no-progress",
    "--exact-timestamps",
    "--no-cli-pager",
}


@dataclass(frozen=True)
class Objekt:
    """Ett objekt i bucketen. `tid` är när det laddades upp."""

    innehall: str
    metadata: dict[str, str] = field(default_factory=dict)
    cache_control: str | None = None
    tid: float = 0


class S3Fel(Exception):
    """Ett anrop som S3 nekar, med felets kod."""

    def __init__(self, kod: str) -> None:
        super().__init__(kod)
        self.kod = kod

    def fran(self, operation: str) -> str:
        """Felet som AWS CLI skriver det. HeadObject ger bara statusen."""
        status, text = STATUSEN[self.kod]
        koden = status if operation == "HeadObject" else self.kod
        return f"An error occurred ({koden}) when calling the {operation} operation: {text}"


@dataclass(frozen=True)
class Bucket:
    """Bucketen i katalogen, med det som har hänt och det som ska nekas."""

    katalog: Path

    def _las(self, namn: str) -> Any:
        fil = self.katalog / f"{namn}.json"
        return json.loads(fil.read_text(encoding="utf-8")) if fil.is_file() else {}

    def _spara(self, namn: str, data: Any) -> None:
        self.katalog.mkdir(parents=True, exist_ok=True)
        (self.katalog / f"{namn}.json").write_text(json.dumps(data), encoding="utf-8")

    def objekten(self) -> dict[str, Objekt]:
        return {nyckel: Objekt(**data) for nyckel, data in self._las("objekten").items()}

    def lagg_in(self, nyckel: str, objekt: Objekt) -> None:
        """Lägger in objektet utan att det räknas som en händelse."""
        self._spara("objekten", {**self._las("objekten"), nyckel: asdict(objekt)})

    def neka(self, operation: str, nyckel: str, kod: str = "AccessDenied") -> None:
        """Varje `GET` eller `PUT` av nyckeln fallerar med koden."""
        self._spara("nekade", {**self._las("nekade"), f"{operation} {nyckel}": kod})

    def tillat(self, operation: str, nyckel: str) -> None:
        """Tar bort det som `neka` lade in, så att anropet lyckas igen."""
        nekade = self._las("nekade")
        del nekade[f"{operation} {nyckel}"]
        self._spara("nekade", nekade)

    def handelserna(self) -> list[str]:
        """Det som lyckades, i ordning: `PUT <nyckel>`, `DELETE <nyckel>`, `INVALIDERA <adress>`."""
        return list(self._las("handelserna") or [])

    def notera(self, handelsen: str) -> None:
        self._spara("handelserna", [*self.handelserna(), handelsen])

    def _prova(self, operation: str, nyckel: str) -> None:
        kod = self._las("nekade").get(f"{operation} {nyckel}")
        if kod:
            raise S3Fel(kod)

    def hamta(self, nyckel: str) -> Objekt:
        self._prova("GET", nyckel)
        objekten = self.objekten()
        if nyckel not in objekten:
            raise S3Fel(SAKNAS)
        return objekten[nyckel]

    def skriv(self, nyckel: str, objekt: Objekt) -> None:
        self._prova("PUT", nyckel)
        self.lagg_in(nyckel, objekt)
        self.notera(f"PUT {nyckel}")

    def ta_bort(self, nyckel: str) -> None:
        kvar = self._las("objekten")
        kvar.pop(nyckel, None)
        self._spara("objekten", kvar)
        self.notera(f"DELETE {nyckel}")


# --- Kommandoraden ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Anrop:
    """Ett anrop till `aws`: flaggorna i ordning och argumenten som inte är flaggor."""

    bucket: Bucket
    flaggorna: list[tuple[str, str]]
    argumenten: list[str]

    def flaggan(self, namn: str) -> str | None:
        return dict(self.flaggorna).get(namn)

    def har(self, namn: str) -> bool:
        return namn in dict(self.flaggorna)

    def nyckeln(self) -> str:
        """Objektets nyckel i `s3api`."""
        return self.flaggan("--key") or ""

    def ar_med(self, relativ: str) -> bool:
        """Det sista filtret som matchar avgör, och utan filter är filen med."""
        filtren = [(f, m) for f, m in self.flaggorna if f in ("--exclude", "--include")]
        traffar = [flaggan for flaggan, monster in filtren if fnmatch(relativ, monster)]
        return not traffar or traffar[-1] == "--include"

    def objektet(self, innehall: str) -> Objekt:
        """Objektet som anropet laddar upp, med metadata och `Cache-Control` ur flaggorna."""
        metadata = _tolka_metadata(self.flaggan("--metadata") or "")
        return Objekt(innehall, metadata, self.flaggan("--cache-control"), time.time())


def _tolka_metadata(text: str) -> dict[str, str]:
    """`namn=värde,namn=värde` eller JSON. S3 gör namnen till små bokstäver."""
    if text.startswith("{"):
        par = json.loads(text)
    else:
        par = dict(del_.split("=", 1) for del_ in text.split(",") if del_)
    return {namn.lower(): varde for namn, varde in par.items()}


def _tolka(bucket: Bucket, argument: list[str]) -> Anrop:
    flaggorna: list[tuple[str, str]] = []
    argumenten: list[str] = []
    kvar = iter(argument)
    for del_ in kvar:
        if del_.startswith("--"):
            flaggorna.append(_flaggan(del_, kvar))
        else:
            argumenten.append(del_)
    return Anrop(bucket, flaggorna, argumenten)


def _flaggan(del_: str, kvar: Iterator[str]) -> tuple[str, str]:
    """Flaggan och dess värde: `--namn=värde`, `--namn värde` eller bara `--namn`."""
    namn, likamed, varde = del_.partition("=")
    if likamed:
        return namn, varde
    return namn, "" if namn in FLAGGOR_UTAN_VARDE else next(kvar)


def _ar_s3(adress: str) -> bool:
    return adress.startswith("s3://")


def _nyckel(adress: str) -> str:
    """Nyckeln i `s3://<bucket>/<nyckel>`."""
    return adress.removeprefix("s3://").partition("/")[2]


def _felet(text: str, kod: int) -> int:
    print(text, file=sys.stderr)
    return kod


# --- aws s3 -------------------------------------------------------------------------------------


def _ladda_upp(anrop: Anrop, fil: Path, nyckel: str) -> int:
    try:
        anrop.bucket.skriv(nyckel, anrop.objektet(fil.read_text(encoding="utf-8")))
    except S3Fel as fel:
        return _felet(f"upload failed: {fil} {fel.fran('PutObject')}", FEL_I_S3)
    return LYCKAT


def _lokala_filer(anrop: Anrop, katalog: Path) -> dict[str, Path]:
    """Filerna i katalogen som filtren tar med, per sökväg i katalogen."""
    filerna = {f.relative_to(katalog).as_posix(): f for f in katalog.rglob("*") if f.is_file()}
    return {relativ: fil for relativ, fil in sorted(filerna.items()) if anrop.ar_med(relativ)}


def _ar_andrad(fil: Path, objekt: Objekt | None) -> bool:
    """Synken laddar upp en fil som saknas, har en annan storlek eller är nyare än objektet."""
    if objekt is None:
        return True
    status = fil.stat()
    return status.st_size != len(objekt.innehall.encode()) or status.st_mtime > objekt.tid


def _sync(anrop: Anrop) -> int:
    katalog, mal = Path(anrop.argumenten[0]), _nyckel(anrop.argumenten[1])
    lokala = _lokala_filer(anrop, katalog)
    fore = anrop.bucket.objekten()
    andrade = {r: fil for r, fil in lokala.items() if _ar_andrad(fil, fore.get(mal + r))}
    koderna = [_ladda_upp(anrop, fil, mal + relativ) for relativ, fil in andrade.items()]
    if anrop.har("--delete"):
        _stada(anrop, mal, lokala)
    return max(koderna, default=LYCKAT)


def _stada(anrop: Anrop, mal: str, lokala: dict[str, Path]) -> None:
    """`--delete` tar bort objekten som filtren tar med och som inte finns i katalogen."""
    under_malet = [n.removeprefix(mal) for n in anrop.bucket.objekten() if n.startswith(mal)]
    for relativ in filter(anrop.ar_med, under_malet):
        if relativ not in lokala:
            anrop.bucket.ta_bort(mal + relativ)


def _cp(anrop: Anrop) -> int:
    kalla, mal = anrop.argumenten
    if _ar_s3(kalla):
        return _ladda_ner(anrop, _nyckel(kalla), mal)
    if anrop.har("--recursive"):
        lokala = _lokala_filer(anrop, Path(kalla))
        return max(_ladda_upp(anrop, fil, _nyckel(mal) + r) for r, fil in lokala.items())
    fil = Path("/dev/stdin" if kalla == "-" else kalla)
    return _ladda_upp(anrop, fil, _nyckel(mal) + (fil.name if mal.endswith("/") else ""))


def _ladda_ner(anrop: Anrop, nyckel: str, mal: str) -> int:
    try:
        innehall = anrop.bucket.hamta(nyckel).innehall
    except S3Fel as fel:
        return _felet(f"fatal error: {fel.fran('HeadObject')}", FEL_I_S3)
    _skriv_lokalt(mal, innehall)
    return LYCKAT


def _skriv_lokalt(mal: str, innehall: str) -> None:
    if mal == "-":
        sys.stdout.write(innehall)
        return
    fil = Path(mal)
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(innehall, encoding="utf-8")


def _rm(anrop: Anrop) -> int:
    anrop.bucket.ta_bort(_nyckel(anrop.argumenten[0]))
    return LYCKAT


# --- aws s3api ----------------------------------------------------------------------------------


def _get_object(anrop: Anrop) -> int:
    try:
        innehall = anrop.bucket.hamta(anrop.nyckeln()).innehall
    except S3Fel as fel:
        return _felet(fel.fran("GetObject"), FEL_FRAN_TJANSTEN)
    _skriv_lokalt(anrop.argumenten[0], innehall)
    return LYCKAT


def _head_object(anrop: Anrop) -> int:
    try:
        objekt = anrop.bucket.hamta(anrop.nyckeln())
    except S3Fel as fel:
        return _felet(fel.fran("HeadObject"), FEL_FRAN_TJANSTEN)
    print(json.dumps({"Metadata": objekt.metadata}))
    return LYCKAT


def _put_object(anrop: Anrop) -> int:
    filen = anrop.flaggan("--body")
    innehall = Path(filen).read_text(encoding="utf-8") if filen else ""
    try:
        anrop.bucket.skriv(anrop.nyckeln(), anrop.objektet(innehall))
    except S3Fel as fel:
        return _felet(fel.fran("PutObject"), FEL_FRAN_TJANSTEN)
    return LYCKAT


def _delete_object(anrop: Anrop) -> int:
    anrop.bucket.ta_bort(anrop.nyckeln())
    return LYCKAT


def _list_objects(anrop: Anrop) -> int:
    borjan = anrop.flaggan("--prefix") or ""
    nycklarna = [{"Key": n} for n in sorted(anrop.bucket.objekten()) if n.startswith(borjan)]
    svaret: Any = {"Contents": nycklarna} if nycklarna else {}
    if anrop.har("--query"):
        svaret = jmespath.search(anrop.flaggan("--query"), svaret)
    print(json.dumps(svaret))
    return LYCKAT


# --- aws cloudfront -----------------------------------------------------------------------------


def _invalidera(anrop: Anrop) -> int:
    anrop.bucket.notera(f"INVALIDERA {anrop.flaggan('--paths')}")
    print("I2EXEMPEL")
    return LYCKAT


def _vanta(_: Anrop) -> int:
    return LYCKAT


HANTERARNA: dict[tuple[str, str], Callable[[Anrop], int]] = {
    ("s3", "sync"): _sync,
    ("s3", "cp"): _cp,
    ("s3", "rm"): _rm,
    ("s3api", "get-object"): _get_object,
    ("s3api", "head-object"): _head_object,
    ("s3api", "put-object"): _put_object,
    ("s3api", "delete-object"): _delete_object,
    ("s3api", "list-objects-v2"): _list_objects,
    ("cloudfront", "create-invalidation"): _invalidera,
    ("cloudfront", "wait"): _vanta,
}


def kor(katalog: Path, argument: list[str]) -> int:
    """Kör `aws` med argumenten mot bucketen i katalogen och ger utgångskoden."""
    hanteraren = None
    with suppress(ValueError):
        tjansten, kommandot = argument[:2]
        hanteraren = HANTERARNA.get((tjansten, kommandot))
    if hanteraren is None:
        return _felet(f"den låtsade aws kan inte {' '.join(argument)}", OKANT_KOMMANDO)
    return hanteraren(_tolka(Bucket(katalog), argument[2:]))
