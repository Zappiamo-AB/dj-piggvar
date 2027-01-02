---
name: "arkitekturgrind"
description: "Så läses och rättas arkitekturgrindens fynd (research R42): cykler, fan-in och fan-out mellan kontexter, filer som ändras ihop över en kontextgräns, dubbletter och spåret från make spar. Förladdas hos implementeraren och förgranskaren."
user-invocable: false
---

# Arkitekturgrinden

Grinden är spärrhaken för arkitekturen, som CodeScene är det för kodhälsan i en fil (research
R42, spec 002 US4). Den jämför måtten med baslinjen i `config/arkitektur-baslinje.json` och
fallerar när något blir sämre. Begreppen står i `docs/doman/ordlista.md`, avsnittet
*Arbetssättet*.

## Kommandona

| Kommando | Vad |
|----------|-----|
| `make arkitekturgrind` | Jämför måtten med baslinjen. Körs i `make check` och i CI |
| `make arkitekturmatt` | Skriver hela rapporten som JSON på stdout: strukturen, historiken och dubbletterna |
| `make spar [<spec>] <scenario>` | Kör testerna som är märkta med scenariot (inte `tests/e2e`) och skriver ut anropen mellan kontexterna, till exempel `make spar us2_s1`. Finns id:t i flera specar anges specen först: `make spar 002 us4_s1` (research R43 punkt 20) |
| `make arkitekturbaslinje` | Skriver om baslinjen och behåller trösklarna och undantagen. Bara med motivering i PR:en |

## Implementeraren

Grinden ingår i `make check`, så den körs innan du svarar. Ändrar du flödet i ett
acceptansscenario kör du också `make spar [<spec>] <scenario>` före och efter, och jämför: ett nytt anrop
mellan kontexter, eller fler anrop än förut, ska bero på uppgiften.

Varje fynd börjar med `Försämring:` och namnger det som ska rättas:

| Fynd | Det brukar betyda | Rätta så här |
|------|-------------------|--------------|
| Ny cykel, eller en cykel som har vuxit | Två kontexter beror på varandra | Lägg en port i den kontext som anropar, och koppla in adaptern i `ingangar` |
| En ny kontext i fan-in eller fan-out | En ny import över en kontextgräns | Behövs beroendet? Gå annars via `ingangar` eller en port. `gemensamt` ska inte importera någon kontext (R42 punkt 12) |
| Två filer i olika kontexter ändras ihop | Gränsen läcker: den ena känner till den andras detaljer | Låt den ägande kontexten publicera ett färdigt värde, som `Prisvisning` gör för prisförslaget |
| Ny dubblett, eller fler block i ett par | Samma kod på två ställen | Lyft ut den, men bara om de två ställena ändras av samma skäl |
| `jscpd:ignore` | Kommentaren gömmer en dubblett | Ta bort kommentaren och rätta dubbletten |
| Grund klon | Gitloggen är inte hel | `git fetch --unshallow` |

Rättar du inte ett fynd, ändra inte baslinjen och skriv inget som gömmer fyndet. Skriv fyndet
under *Till huvudagenten* med ditt förslag: rättelse i en senare uppgift, eller att baslinjen
uppdateras med motivering. Huvudagenten tar det till ägaren. En autonom session kan inte skriva
baslinjen, och stannar och frågar.

Historiken räknar grenens commits som inte finns på `main` som en enda commit, som efter
squash-mergen (R42 punkt 13). Hur du delar upp commitarna påverkar alltså inte grinden. Lokalt
mäts grenen mot den `origin/main` som senast hämtades, så kör `git fetch origin main` om
siffrorna ser konstiga ut.

Skriver grinden `Bättre:` och föreslår `make arkitekturbaslinje`, säg det under *Till
huvudagenten*. Uppdatera inte baslinjen själv.

## Förgranskaren och granskningen

Du kör inte grinden. Läs utfallet i CI: steget *Arkitekturgrind* i jobbet *Lint, typkontroll,
arkitektur och tester*. Efter en push med bara dokument kör steget *Kontrollerna för dokument*
grinden i stället (research R66 punkt 3). Lokalt läses loggen med `gh run view <id> --log` (sök på
`Arkitekturgrinden`). Granskningen i CI får inte läsa loggarna och ser bara om jobbet är grönt
eller rött (`gh pr checks`).

- Ett fynd i CI är *Blockerande*.
- Ändrar PR:en `config/arkitektur-baslinje.json` ska PR-beskrivningen säga varför (R42 punkt
  3). En försämring utan motivering är *Blockerande*.
- Raden `Bättre:` utan uppdaterad baslinje är ett *Förslag*: uppdatera baslinjen i samma PR.
- En ny `jscpd:ignore`, en ny import under `if TYPE_CHECKING:` som går runt en kontextgräns
  eller ett nytt sätt att skriva baslinjen utöver `make arkitekturbaslinje` är *Blockerande*, även om grinden är grön.
  Undantaget är `historik.undantag` (R42 punkt 16), som skrivs för hand. Ett nytt eller ändrat
  undantag utan fältet `beslut`, eller utan ägarens beslut och motivering i PR-beskrivningen,
  är *Blockerande*.
