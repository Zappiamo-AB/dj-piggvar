# R65. Större brödtext (beslut 2027-01-02)

[Tillbaka till indexet](../research.md)

**Beslut** (ägaren, T462): brödtexten blir större i förhållande till annan text.

| Text | Förut | Nu |
|---|---|---|
| Brödtext (`body`, grundstorleken i `.dp`), också i sidornas sektioner och listor | 16 px / 1,5 | 18 px / 1,6 |
| Ingress (`lead`, `.dp-hero__lead`, `.dp-profile__lead`) | 18 px / 1,55 | 20 px / 1,55 |
| Svaren i Vanliga frågor (`.dp-faq__a`) | 16 px / 1,6 | 18 px / 1,6 |
| DJ-kortens presentation (`.dp-dj__bio`) | 14 px / 1,45 | 16 px / 1,5 |
| Utrustningskortens text (`.dp-equip__desc`) | 14 px / 1,5 | 16 px / 1,5 |

- **Oförändrat:** rubriker, frågorna i Vanliga frågor, knappar, menyn, formulärfält och val,
  kalkylatorns rader och priser, etiketter, hjälptext, felmeddelanden och sidfoten.
- **Ny token `ui`**, 16 px / 1,5, för formulärvärden och mejl, som förut använde `body`. Det som i
  dag ärver 16 px från `.dp` och står i listan *Oförändrat* får storleken från `ui`.
- *Oförändrat* gäller både storlek och radavstånd. Det som ärver radavståndet 1,5 från `.dp` får
  det från `ui`.
- **Löptext som följer med** till 18 px / 1,6: styckena i dialogen och i kvittot och
  företagsuppgifterna på Kontakt. Länken till bokningsvillkoren i formuläret och hopplänken
  behåller 16 px / 1,5 (huvudagentens val efter mätningen i T462).
- **Mejlen ändras inte.** `templates/mejl/tokens.toml` speglar `ui` i stället för `body`.
- Ingressen växer med brödtexten, eftersom de annars hade blivit lika stora.
- Textspalten är 68 tecken bred (`68ch`) och blir därför bredare på stora skärmar, från 653 till
  734 px, med lika många tecken per rad som förut.
- Inget får hamna utanför skärmen från 320 px (FR-054).

**Alternativ som övervägdes**: 17 px med oförändrad ingress. Skillnaden hade knappt märkts.
