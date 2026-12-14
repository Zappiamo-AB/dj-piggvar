# R22. Musik på DJ-sidorna (FR-037, FR-040)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: En **fasad** som laddar spelaren först vid klick.
- I Studio anger redigeraren titel och länk. En valideringsregel tillåter bara länkar till
  `soundcloud.com`, `mixcloud.com` och `open.spotify.com`.
- Bygget gör om länken till tjänstens inbäddnings-URL och renderar ett kort med titel, tjänstens
  namn, texten "Spelas via SoundCloud. När du klickar laddas SoundClouds spelare, som kan sätta
  cookies." och en Spela-knapp.
- Utan JavaScript är Spela-knappen en vanlig länk till mixen hos tjänsten.
- Med JavaScript ersätter ett litet skript (`frontend/src/mixspelare.ts`) kortet med tjänstens
  `<iframe>` och startar uppspelningen när det går.
- CSP: `frame-src https://w.soundcloud.com https://www.mixcloud.com https://open.spotify.com`.
  Inga skript från tjänsterna laddas i sajtens egen sida.

**Motivering**: Inga anrop eller cookies från tredje part innan besökaren väljer det
(constitution IV). Lighthouse påverkas inte, eftersom spelaren inte laddas vid sidvisning.

**Alternativ som övervägdes**: Inbäddning direkt (anrop och cookies vid sidvisning, sämre
prestanda), en egen spelare med ljudfiler (upphovsrätt och lagring, YAGNI), att hämta titeln
via oEmbed vid bygget (ännu ett beroende till tjänsterna; titeln skriver redigeraren in).
