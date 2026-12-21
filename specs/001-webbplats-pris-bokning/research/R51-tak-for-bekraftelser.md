# R51. Tak för bekräftelsemejlen (beslut 2026-12-21)

[Tillbaka till indexet](../research.md)

Säkerhetsgenomgången 2026-12-21 (spec 002, research R46) gav uppgiften T311: ett tak för
antalet mejl per dygn, med larm. Gränserna per IP-adress och e-postadress (FR-018, research
R7) gäller per avsändare. De begränsar inte hur många bekräftelser sajten skickar totalt, och
många studsar eller klagomål kan få AWS att granska eller stoppa SES-kontot. Besluten gäller
spec revision 11 (FR-059, US2-15).

1. **Taket gäller bekräftelserna till besökarna**, inte mejlen till DJ Piggvar, som bara går
   till företagets egen adress. Högst 30 bekräftelser per dygn för hela sajten (ägarens beslut
   2026-12-21). Dygnet räknas i UTC, som de andra gränserna (data-model §6).
2. **En förfrågan över taket sparas** och mejlas till DJ Piggvar, men besökaren får ingen
   bekräftelse via mejl och ser det på skärmen med referensnumret (ägarens beslut). Ingen
   förfrågan går förlorad (SC-004).
3. **DJ-mejlet säger att bekräftelsen inte skickades** (ägarens beslut), så att det syns
   redan innan larmet når fram. Larmämnets prenumeration är inte bekräftad förrän T271 är
   klar.
4. **Larmet när taket nås** går till larmämnet: API-Lambdan loggar `bekraftelsetak_natt`,
   och ett mätfilter på loggen ger ett larm vid första träffen (`contracts/mejl.md`,
   *Leverans*).
5. **Larm på SES-kontots rykte** (ägarens beslut, T329): larm till larmämnet när
   `Reputation.BounceRate` når 0,05 eller `Reputation.ComplaintRate` når 0,001, de nivåer som
   AWS rekommenderar för larm. De ligger under nivåerna där AWS granskar eller pausar kontot
   ([Creating reputation monitoring alarms using CloudWatch](https://docs.aws.amazon.com/ses/latest/dg/reputationdashboard-cloudwatch-alarm.html)).

6. **Känd rest** (förgranskningen av PR #165): taket räknas precis innan förfrågan sparas,
   eftersom `mejl_besokare` måste vara bestämd när posten skrivs. Stoppas sparandet ändå, av en
   möjlig dubblett som kom in samtidigt eller av ett tekniskt fel, har försöket räknats utan att
   något sparades. Taket nås då något tidigare den dagen, och ingen förfrågan stoppas. Att räkna
   efter sparandet skulle kräva att statusen ändras i en andra skrivning, och det väger inte upp
   så sällsynta fall.

**Alternativ som valdes bort**:
- Att avvisa förfrågan över taket, som vid FR-018: enklast, men riktiga förfrågningar går
  förlorade den dagen.
- Ett tak på 10 eller 50 per dygn: 10 kan nås en bra dag efter lansering, och med 50 hinner
  fler mejl gå i väg innan taket gäller.
- Bara larmet, utan raden i DJ-mejlet: larmet når ingen förrän T271 är klar.
