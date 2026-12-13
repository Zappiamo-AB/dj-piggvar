---
name: "acceptanstester"
description: "Mönstren för tester i DJ Piggvar: var ett test hör hemma, hur det heter, hur bevis() används och hur ett rött test visas. Förladdas hos testskrivaren."
user-invocable: false
---

# Testernas mönster

Kraven står i konstitutionen, princip II (`.specify/memory/constitution.md`), och i regel 2 i
`CLAUDE.md`. Den här skillen säger var testerna ligger och hur de ser ut i det här repot.

## Var testet hör hemma

| Katalog | Vad som prövas där | Körs med |
|---------|--------------------|----------|
| `tests/unit/<kontext>/` | Domän och tillämpning i en kontext, utan nät och filer | `make test` |
| `tests/unit/test_<skript>.py` | Skripten i `scripts/` | `make test` |
| `tests/integration/` | Adaptrar och ingångar, API:et från anrop till svar | `make test` |
| `tests/arkitektur/` | Reglerna för lager och kontexter (import-linter) | `make test` |
| `tests/infra/` | CDK-stackarna, mot den syntetiserade mallen | `make test` |
| `tests/innehall/` | Innehållet: ögonblicksbilden, källorna och byggkontrollerna | `make test` |
| `tests/sajt/` | Den byggda sajten i `dist/`, utan webbläsare | `make check` |
| `tests/e2e/` | Acceptansscenarier i Chromium och WebKit mot den lokala servern | `make e2e` |
| `tests/smoke/` | Den driftsatta sajten | CI efter driftsättning, inte lokalt |

Ett acceptansscenario som besökaren ser i webbläsaren hör hemma i `tests/e2e/`. Samma
scenario prövas ofta också i `tests/sajt/` eller `tests/integration/`, eftersom sajten ska
fungera utan JavaScript. Läs en grannfil i katalogen innan du skriver, och använd dess
fixturer och hjälpfunktioner (`conftest.py`) i stället för att skriva egna.

## Namn

- Ett test per acceptansscenario, med scenariots id först i namnet:
  `test_us1_s3_resa_inom_ostergotland`. Resten av namnet säger vad som prövas, på svenska
  utan å, ä och ö, med begreppen i `docs/doman/ordlista.md`.
- Tester som inte hör till ett scenario (grenar i prislogiken, skript, hooks) får ett namn
  som är en mening om beteendet: `test_efterarbetaren_far_inte_skriva_filer`.
- Flera fall av samma regel skrivs med `pytest.mark.parametrize`, inte som en loop i testet.

## `bevis()`

Ett acceptanstest i `tests/e2e/` tar fixturen `bevis` (`tests/e2e/conftest.py`) och anropar
`bevis(page, "us1_s3")` som sista rad, efter den sista kontrollen. Id:t är scenariots, med
små bokstäver och understreck. Skärmbilden hamnar i PR:ens granskningsunderlag (research R30).

## Kodhälsa i testfiler

Kodhälsogrinden i CI gäller också testfiler: en ny testfil ska ha 10,0 och ingen funktion
med flera villkor eller loopar efter varandra (Bumpy Road Ahead). Håll hjälpfunktionerna
små, med ett block var, och ge varje steg en egen funktion med ett namn som säger vad den
avgör. Du har inte verktyget för granskningen. Huvudagenten kör den på dina filer före
commit och skickar fynden till dig.

## Värden

Belopp, texter och gränsvärden tas ordagrant ur `spec.md`, `config/prisregler.toml` och
`content/sv/ui.toml`. Räkna inte fram ett förväntat belopp med samma formel som koden har.
Skriv talet som specen anger.

## Rött av rätt skäl

Kör varje nytt test innan du svarar: `uv run pytest <fil>::<test>`, eller `make e2e` för
webbläsartester. Testet ska fallera för att beteendet saknas: en kontroll som inte håller,
eller en import av något som inte finns än. Det är inte klart om det

- fallerar på ett fel i testet (stavfel, fel fixtur, fel sökväg),
- redan är grönt. Då finns beteendet, och det skrivs under *Öppna frågor*.

Prislogiken (`src/djpiggvar/prissattning/doman/`) ska ha 100 % grentäckning, och `make test`
faller annars. Skriv enhetstester
för de grenar som scenarierna inte når. Grenar som implementeraren lägger till senare kommer
tillbaka till dig med `fil:rad`.
