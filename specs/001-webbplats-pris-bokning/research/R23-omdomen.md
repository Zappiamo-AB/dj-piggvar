# R23. Omdömen (FR-039)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Omdömen är ett eget dokument i Sanity med text, namn (som kunden har godkänt),
eventtyp, datum, källa (Google, Facebook, mejl, annat) och valfri länk. Källa och datum är
obligatoriska enligt valideringen. Startsidan visar de tre senaste, och varje eventtypsida
visar de senaste för sin typ. Ingen strukturerad data för omdömen (R12).

**Motivering**: Enklast möjliga lösning som uppfyller kravet på verkliga omdömen med källa.

**Alternativ som övervägdes**: Hämta omdömen automatiskt från Google via Places API. Enligt
Googles regler får innehåll från Places API i stort sett inte sparas (bara plats-id:t), och
omdömen måste visas med författarens namn och Googles attribution. Det skulle kräva ett anrop
till Google vid varje sidvisning eller i en Lambda, och verksamheten behöver en Google-profil.
Specen utesluter det i den här versionen.
