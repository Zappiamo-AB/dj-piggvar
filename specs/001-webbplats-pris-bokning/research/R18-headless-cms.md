# R18. Val av headless CMS

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: **Sanity**, med gratisplanen (Free).

- **Platser**: upp till 20, vilket räcker för "under 10 redigerare" (SC-007).
- **Roller**: gratisplanen har bara Administratör och Läsare, så alla redigerare blir
  administratörer. Det stämmer med specens "alla redigerar allt" (FR-027), men varje redigerare
  kan då också bjuda in och ta bort andra och ändra projektets inställningar. Risken hanteras med
  nattliga säkerhetskopior (R24) och med att ägaren ser över medlemslistan. Roller som begränsar
  kräver Growth (15 USD per plats och månad).
- **Innehållsmodell som kod**: Sanity Studio är en TypeScript-app i repot (`cms/`) där
  dokumenttyper, fält och valideringsregler definieras. Det uppfyller constitution VII.
  Studio driftsätts gratis på `<namn>.sanity.studio`.
- **Validering vid publicering**: obligatoriska fält, alternativtext för bilder (FR-030) och
  källa och datum för omdömen (FR-039) är valideringsregler i Studio som stoppar publiceringen.
  Content Lake kontrollerar inte reglerna vid skrivningar via API:t, så bygget gör samma
  kontroller igen (R31).
- **Samtidig redigering**: Studio redigerar i realtid och visar vem som redigerar. Ändringar
  slås ihop, och historik finns (kantfallet i specen).
- **Datalagring**: enligt Sanitys egna svarssidor ligger Content Lake hos Google Cloud i
  europe-west1 (Belgien). Ett personuppgiftsbiträdesavtal (DPA) finns. *Kontrolleras mot
  Sanitys aktuella dokumentation innan DJ:arnas uppgifter läggs in.* Endast DJ:arnas egna
  uppgifter, som de har godkänt, och omdömen lagras där. Besökarnas uppgifter lagras aldrig i
  Sanity (FR-033).
- **Publika dataset**: gratisplanens dataset är publika. Publicerat innehåll går alltså att
  läsa via API:t utan inloggning, men det publiceras ändå på sajten. Utkast är inte publika.
  Bygget behöver därför ingen hemlig token.
- **Två projekt** *(ändrat 2026-12-12, R31)*: `djpiggvar` för produktion och `djpiggvar-test`
  för testmiljön och automatiska tester, båda på gratisplanen. Gratisplanen har bara publika
  dataset och inga egna roller, så en token med skrivrätt gäller alla dataset i ett projekt.
  Ett eget testprojekt gör att CI:s token inte kan ändra produktionsinnehållet.

**Motivering**: Den enda vanliga molnbaserade CMS-tjänsten vars gratisplan räcker för flera
redigerare (enligt jämförelser 2026), med innehållsmodellen som kod och data i EU.

**Alternativ som övervägdes**:

| CMS | Gratis platser | Varför inte |
|-----|----------------|-------------|
| Contentful | 10 | Innehållsmodellen är inte kod på samma sätt (migreringsskript), och lagring i EU bara i Enterprise |
| Hygraph | 3 | För få platser |
| Storyblok, Prismic, DatoCMS | 1–2 | För få platser |
| Payload eller Directus på AWS | obegränsat | Kräver en server och databas som alltid är igång. Det spräcker budgeten och strider mot "serverlöst först" |
| Decap, Keystatic (Git-baserade) | – | Valdes bort av ägaren: redigerare behöver GitHub-konto |

*Prisuppgifterna kommer från tredjepartsjämförelser 2026 och ska kontrolleras på
sanity.io/pricing innan projektet skapas.*
