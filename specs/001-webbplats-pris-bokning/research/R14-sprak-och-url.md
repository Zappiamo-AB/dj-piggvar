# R14. Språk och URL:er

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut** (ändrat i revision 2): Redaktionellt innehåll ligger i CMS:et med ett fält per språk
(`{sv, en}`), se R18 och [contracts/innehallsmodell.md](../contracts/innehallsmodell.md).
Systemtexter ligger i `content/sv/ui.toml`: gränssnitt, felmeddelanden, prisradstexter och
mejltexter. De används både av bygget och av Lambdan, och Lambdan är inte beroende av CMS:et. Svenska ligger i
roten (`/pris-och-boka/`). Ett framtida engelskt språk läggs i `/en/` med egna sluggar i
`content/en/`. Bygget loopar över en lista med publicerade språk (i dag bara `sv`) och skriver
`hreflang` och `x-default` när det finns mer än ett språk.

**Motivering**: FR-024 och constitution VI. Strukturerad TOML kräver inget Markdown-beroende,
och mallarna bestämmer markup och semantik.

**Alternativ som övervägdes**: Allt i TOML (revision 1, går inte att redigera utan Git),
dokument per språk i CMS:et (svårare att hålla språkversionerna i synk än fält per språk),
gettext (opraktiskt för långa texter).
