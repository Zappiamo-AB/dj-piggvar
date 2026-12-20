"""Kravmatrisen: scenarier och FR-krav med tester, bevis, luckor och avvikelser (T289, R43).

Skriptet läser acceptansscenarierna (de numrerade punkterna under *Acceptance Scenarios* i
varje user story) och FR-kraven i varje `specs/*/spec.md`, och testerna med märkningen
`@pytest.mark.scenario("<spec>", "<id>")` med pytests insamling i samma process, också
`tests/e2e` (research R43 punkt 5 och 6). Rapporten är text på stdout:

- ett scenario per rad med antalet tester per nivå och om något av dem anropar
  `bevis(page, ...)` med scenariots id eller id:t följt av `_` (R30). Ett bevis-id som inte är
  en sträng i koden räknas för testets märkta scenarier. En parametriserad testfunktion är ett
  test. Ett scenario utan test är en `lucka`, eller `manuellt` när specen säger att det
  kontrolleras för hand,
- ett FR-krav per rad med scenarierna som nämner det, eller `lucka`,
- avvikelserna: en märkning med ett scenario som inte finns, ett id i namnet som inte stämmer
  med märkningen och ett id i namnet utan märkning,
- täckningen per scenario ur coverage.py:s kontexter (`--cov-context=test`, punkt 8): filerna i
  `src/djpiggvar/` som scenariots tester kör, och raderna som inget scenariotest kör.

Matrisen är en rapport och lyckas också när den visar luckor (punkt 7). Samma commit och samma
data ger samma text.

    uv run python scripts/kravmatris.py [--rot KATALOG] [--data KATALOG]
"""

from __future__ import annotations

import sys

from kravmatris_data import Scenario, Specen, Testet, las_specarna, samla_testerna
from kravmatris_tackning import tackningens_rader
from tackning import NIVAERNA, datakatalogen, tolken

LUCKA = "lucka"


def _id_nyckel(scenario: Scenario) -> tuple[str, int, int]:
    return (scenario.spec, scenario.user_story, scenario.nummer)


def _ar_bevis_for(bevis_id: str, scenario: Scenario) -> bool:
    return bevis_id == scenario.id or bevis_id.startswith(f"{scenario.id}_")


def har_bevis(scenario: Scenario, testerna: list[Testet]) -> bool:
    """Om något av scenariots tester anropar `bevis(page, ...)` med scenariots id."""
    for testet in testerna:
        if testet.bevis_utan_strang:
            return True
        if any(_ar_bevis_for(bevis_id, scenario) for bevis_id in testet.bevis):
            return True
    return False


def _antalen_per_niva(testerna: list[Testet]) -> str:
    nivaerna = sorted(
        {testet.niva for testet in testerna},
        key=lambda niva: (NIVAERNA.index(niva) if niva in NIVAERNA else len(NIVAERNA), niva),
    )
    return " ".join(
        f"{niva}={sum(1 for testet in testerna if testet.niva == niva)}" for niva in nivaerna
    )


def scenariots_rad(scenario: Scenario, testerna: list[Testet]) -> str:
    rubrik = f"{scenario.spec} {scenario.id}"
    if testerna:
        bevis = "ja" if har_bevis(scenario, testerna) else "nej"
        return f"{rubrik}  {_antalen_per_niva(testerna)} bevis={bevis}"
    return f"{rubrik}  {'manuellt' if scenario.manuellt else LUCKA}"


def kravets_rad(spec: str, kravet: str, scenarierna: list[Scenario]) -> str:
    namner = [s.id for s in scenarierna if s.spec == spec and kravet in s.krav]
    return f"{spec} {kravet}  {'scenarier: ' + ', '.join(namner) if namner else LUCKA}"


# --- Avvikelserna ----------------------------------------------------------------


def avvikelserna_for(testet: Testet, scenarierna: set[tuple[str, str]]) -> list[str]:
    """Skälen till att testets märkning eller namn inte stämmer med specarna."""
    skalen = [
        f"{spec}:{id_} finns inte i specen"
        for spec, id_ in testet.markningar
        if (spec, id_) not in scenarierna
    ]
    if testet.id_i_namnet and not testet.markningar:
        skalen.append(f"{', '.join(i for _, i in testet.id_i_namnet)} i namnet, ingen märkning")
    elif not testet.namnet_stammer():
        markt = ", ".join(f"{spec}:{id_}" for spec, id_ in testet.markningar)
        skalen.append(f"id:t i namnet stämmer inte med märkningen {markt}")
    return skalen


def avvikelsernas_rader(testerna: list[Testet], specarna: list[Specen]) -> list[str]:
    scenarierna = {(s.spec, s.id) for spec in specarna for s in spec.scenarier}
    return sorted(
        f"  {testet.nodeid}: {skalet}"
        for testet in testerna
        for skalet in avvikelserna_for(testet, scenarierna)
    )


# --- Matrisen --------------------------------------------------------------------


def sammanfattningen(specen: Specen, testerna: list[Testet]) -> str:
    """Antalen för en spec, som huvudagenten och PR:en kan läsa av."""
    med_test = [s for s in specen.scenarier if testerna_for(s, testerna)]
    manuella = [s for s in specen.scenarier if s.manuellt and s not in med_test]
    luckor = len(specen.scenarier) - len(med_test) - len(manuella)
    utan_scenario = [k for k in specen.krav if not any(k in s.krav for s in specen.scenarier)]
    return (
        f"  spec {specen.nummer}: {len(specen.scenarier)} scenarier, {len(med_test)} med test, "
        f"{len(manuella)} manuella, {luckor} utan test; {len(specen.krav)} FR-krav, "
        f"{len(utan_scenario)} utan scenario"
    )


def testerna_for(scenario: Scenario, testerna: list[Testet]) -> list[Testet]:
    return [t for t in testerna if (scenario.spec, scenario.id) in t.markningar]


def matrisen(specarna: list[Specen], testerna: list[Testet]) -> list[str]:
    scenarierna = sorted((s for spec in specarna for s in spec.scenarier), key=_id_nyckel)
    avvikelserna = avvikelsernas_rader(testerna, specarna)
    return [
        "Scenarierna: antalet tester per nivå och bevis (research R43 punkt 6):",
        *(scenariots_rad(s, testerna_for(s, testerna)) for s in scenarierna),
        "",
        "FR-kraven och scenarierna som nämner dem:",
        *(kravets_rad(spec.nummer, krav, scenarierna) for spec in specarna for krav in spec.krav),
        "",
        f"Avvikelser ({len(avvikelserna)}):",
        *avvikelserna,
        "",
        "Sammanfattning:",
        *(sammanfattningen(spec, testerna) for spec in specarna),
    ]


def main() -> None:
    args = tolken("Skriver kravmatrisen för specarna och testerna (research R43).").parse_args()
    specarna = las_specarna(args.rot)
    insamlade = samla_testerna(args.rot)
    rader = [
        *matrisen(specarna, insamlade.testerna),
        "",
        *tackningens_rader(args.rot, datakatalogen(args), specarna, insamlade.testerna),
    ]
    sys.stdout.write("\n".join(rader) + "\n")
    if insamlade.fel:
        sys.exit(
            f"Matrisen saknar testerna i filerna som pytest inte kunde samla in: "
            f"{', '.join(insamlade.fel)}"
        )


if __name__ == "__main__":
    main()
