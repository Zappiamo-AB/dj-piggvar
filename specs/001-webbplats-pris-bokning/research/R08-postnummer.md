# R8. Postnummer till kommun

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: **GeoNames postnummerdata för Sverige** (CC BY 4.0, källa nämns på
integritets- eller kontaktsidan). Ett skript, `scripts/bygg_postnummer.py`, gör om den till
`data/postnummer.json` (postnummer → kommunkod) och skriver en rapport. Kommunkod saknas för
vissa postnummer. Då används i tur och ordning:

1. Ortnamnet: om alla postnummer med samma ort och län som har kommunkod pekar på samma kommun,
   används den.
2. En manuell fil, `config/postnummer_tillagg.toml`, för fall som inte går att lösa automatiskt.
3. Annars sparas postnumret med kommunkod `okänd`. Det är ett giltigt postnummer i zonen
   "Övriga Sverige" (prisförslaget märks "exklusive resa"), så kunden får aldrig ett för lågt pris.

Rapporten listar varje postnummer i Östergötlands och Västra Götalands län som fortfarande
saknar kommun, så att de kan läggas till manuellt.

**Fakta från kontrollen 2026-12-12**: Filen har 18 887 unika postnummer och inga dubbletter.
3 055 saknar kommunkod, varav 49 i Östergötland och 439 i Västra Götaland (mest Göteborg och
Borås). Steg 1 löser 1 894 av de 3 055. Kontrollerade exempel: 582 22 → 0580 Linköping,
602 22 → 0581 Norrköping, 431 30 → 1481 Mölndal, 411 05 → 1480 Göteborg, 111 20 → 0180 Stockholm.

**Motivering**: Öppen licens, en fil, en kolumn per postnummer. Specens antagande om "öppen
datakälla som uppdateras manuellt" uppfylls. Postnummer som spänner över flera kommuner har en
rad i GeoNames, vilket motsvarar "den kommun som postnumret främst hör till".

**Alternativ som övervägdes**: PostNords postnummerfil (licensavgift), punkt-i-polygon mot
Lantmäteriets kommungränser med postnumrets koordinater (mer data och mer kod; kan bli ett
senare steg om rapporten visar många luckor), extern API vid varje anrop (beroende, latens,
integritet).
