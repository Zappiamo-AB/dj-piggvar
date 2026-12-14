# R13. Typsnitt och tredjepartsanrop

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Typsnitten (Space Grotesk, IBM Plex Sans, IBM Plex Mono, alla SIL OFL) hostas på
sajten som WOFF2 med latinska tecken. Bygget tar bort raden `@import url("https://fonts.googleapis.com/...")`
ur `design-system/components/bundle.css` när filen kopieras, och lägger till en egen
`fonts.css`. Filerna i `design-system/` ändras inte.

**Motivering**: Inget anrop till Google (GDPR-risk enligt praxis i EU) och ingen extra
DNS-uppslagning (bättre Lighthouse). Content Security Policy kan då vara `default-src 'self'`, med undantaget `frame-src` för
musiktjänsterna, som bara används efter ett klick (R22).
Designsystemet kan fortfarande bytas ut genom att filerna ersätts (FR-023).

**Alternativ som övervägdes**: Google Fonts direkt (enklast, men se ovan), att ändra
`bundle.css` i designsystemet (skrivs över vid nästa export).
