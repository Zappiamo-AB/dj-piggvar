# R38. Formuläret för bokningsförfrågan (beslut 2026-12-16)

Del av [research för 001-webbplats-pris-bokning](../research.md).

Ägarens svar 2026-12-16 på sex frågor inför en autonom session för de återstående uppgifterna i
US2 (T071, T072, T185, T079, T242, T243). Svaren står ordagrant i kursiv stil.

**Beslut**:

1. *"Ja, ett formulär."* Kalkylatorn och förfrågan är ett och samma `<form>` på Pris och boka.
   BookingForms steg 1 (Event) är kalkylatorns fält, inte en kopia av dem. Formuläret postar till
   `/api/forfragan` med knappen "Skicka bokningsförfrågan" (FR-055). Med JavaScript räknas
   priset ut direkt (FR-010) och knappen "Räkna ut pris" visas inte. Utan JavaScript visas alla
   steg på en sida, och knappen "Räkna ut pris" finns kvar med `formaction="/api/prisforslag"`.
   Svaret är då sidan Pris och boka med prisförslaget och kontaktfälten
   (`contracts/api.openapi.yaml`), med det besökaren har fyllt i kvar. Så ser besökaren priset
   innan förfrågan skickas även utan JavaScript.
2. *"Ja, vi kan länka till 404-sidor."* Formuläret länkar till `/integritet/` och
   `/bokningsvillkor/` (FR-013, FR-048) fast sidorna byggs först i US3 (T094). Sidfoten länkar
   redan dit.
3. *"Sessionen kan skriva, jag granskar."* Systemtexter som formuläret behöver och som saknas i
   `content/sv/ui.toml` (fältens etiketter, stegens namn, svarstiden, godkännandet, "Fylls i om
   du bokar som företag", kvittot och dialogen) skrivs av sessionen. Ägaren granskar dem i PR:en.
4. *"Kör på två."* Organisationsnumret har två felmeddelanden: ett när formatet är fel
   (`NNNNNN-NNNN`) och ett när kontrollsiffran inte stämmer ("Kontrollera organisationsnumret",
   som i BookingForm). Servern skiljer på dem (T250).
5. *"Servern ska vara källan."* Och på följdfrågan: *"Jag tycker vi ska behålla approachen att
   validera när besökaren lämnar ett fält, men bara för javascript-klienter."* Valt alternativ:
   *"Mallen renderar regler"*. Reglerna och gränserna finns bara i Python. Mallen skriver ut dem
   som HTML-attribut (`required`, `maxlength`, `pattern`, `type="email"`) och feltexterna från
   `content/sv/ui.toml` vid fälten. `frontend/src/forfragan.ts` läser attributen och validerar
   när besökaren lämnar ett fält och vid Fortsätt, som BookingForm säger. Den har inga egna
   regler eller texter. Formuläret har `novalidate`, så att webbläsaren utan JavaScript inte
   validerar själv. Servern prövar allt igen vid skicka. Det som attributen inte kan uttrycka,
   till exempel kontrollsiffran i organisationsnumret, prövas bara av servern och visas vid
   fältet efter skicka (T072), och formuläret går då till steget med det första felet.
6. *"Ja."* Den nedskalade loggan till bekräftelsen (T242) får skapas med macOS `sips` ur
   designsystemets logotyp. Filen `templates/mejl/logga.png` checkas in. `sips` blir inget
   beroende i bygget eller i CI.
   *Tillägg 2026-12-17:* med bara `sips` blev filen 48 kB, över gränsen på 20 kB, så den
   kvantiserades sedan med Pillow till 7 kB. Ägaren godkände det i #119. Pillow används bara
   när filen skapas och blir inget beroende i bygget, i CI eller i Lambdan.

**Motivering**: Ett formulär gör att eventets uppgifter bara finns på ett ställe, så att priset
på skärmen och i förfrågan räknas från samma fält. Utan JavaScript ger två knappar samma väg som i
dag (räkna ut pris, sedan skicka) utan en sida till. Att mallen skriver ut serverns regler ger
besökaren fel direkt vid fältet utan att reglerna och texterna kan glida isär mellan webbläsaren
och servern, och utan ett anrop per fält.

**Alternativ som övervägdes**: Två formulär, där förfrågans steg 1 upprepar kalkylatorns fält
(eventet kunde då ändras på två ställen med olika pris). Validering i webbläsaren med egna regler
(dubblerar serverns regler). Ett API-anrop som kör serverns validering varje gång ett fält
lämnas (ett Lambda-anrop per fält, kall start omkring 1 s, och en ändring i API-kontraktet).
Ingen validering förrän vid skicka (ägaren ville behålla BookingForms regel). Att bygga
Integritet och Bokningsvillkor (T094) före formuläret (drar in US3 i US2).
