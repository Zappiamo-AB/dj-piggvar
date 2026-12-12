# MixCard

En mix eller spellista från SoundCloud, Mixcloud eller Spotify, som en fasad som laddar tjänstens spelare först när besökaren klickar på Spela.

## Delar
- `.dp-card.dp-mix`: kortet. `.dp-mix__service` (tjänstens namn), `.dp-mix__title` och `.dp-mix__note` (att spelaren laddas från tjänsten och kan sätta cookies).
- Spela-knappen är en `<a class="dp-btn dp-btn--secondary">` till mixen hos tjänsten. Med JavaScript tar skriptet över klicket och laddar spelaren i `.dp-mix__player` i stället.
- `.dp-mix__player`: ytan där tjänstens `<iframe>` hamnar. Den finns bara efter klicket.
- `.dp-mixes`: rutnät med `minmax(280px, 1fr)`.

## Konsumenten tillhandahåller
Titel och länk från redigeringsverktyget, och skriptet som byter knappen mot spelaren.

## Regler
- Sidan får inte kontakta tjänsten förrän besökaren har klickat. Inga förhandsbilder eller skript från tjänsten innan dess.
- Skriv alltid ut tjänstens namn och anteckningen om cookies före klicket.
- Utan JavaScript öppnar knappen mixen hos tjänsten.
- Inga varumärkesikoner för tjänsterna. Namnet räcker.
