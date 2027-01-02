# R64. Startsidan utan prisavsnitt (beslut 2027-01-02)

[Tillbaka till indexet](../research.md)

**Beslut** (ägaren, T460): prisavsnittet, "Så räknar vi priset", tas bort från startsidan. Det
räcker att det finns på Pris och boka (FR-022). Det ersätter startsidans prisavsnitt i T345.

- **Startsidans datum.** Startsidan visar inte längre genererade priser, så den dateras efter sitt
  eget dokument och faktan när den visas (T355), inte efter prisreglerna (research R26 och R54
  punkt 5). Det gäller "Senast uppdaterad", `dateModified` och `<lastmod>`.
- **Vägen till priset.** Knappen "Räkna ut pris" överst på startsidan är kvar. Vill redigerarna
  nämna ett pris på startsidan skriver de en egen sektion med en platshållare, till exempel
  `{pris:grundpaket}` (`contracts/innehallsmodell.md`).
- **Känd begränsning.** Med en sådan platshållare följer beloppet prisreglerna, men startsidans
  datum ändras inte när priset gör det. Det är godtaget, eftersom ingen sektion på startsidan
  använder en platshållare i dag. Ska datumet följa priset blir det en egen uppgift.

**Alternativ som övervägdes**: en ruta i Sanity som visar eller döljer avsnittet, och redigerbar
text i Sanity. Båda kräver mer kod i Studio och bygget utan att behovet finns.
