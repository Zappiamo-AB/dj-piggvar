# Research: DJ Piggvar webbplats – pris online och bokningsförfrågan

**Fas**: 0 (Outline & Research) | **Datum**: 2026-12-12 | **Plan**: [plan.md](./plan.md)

Varje avsnitt följer formatet *Beslut – Motivering – Alternativ som övervägdes*. Alla punkter som
var "NEEDS CLARIFICATION" i Technical Context är lösta här.

**Revision 2** (spec rev. 2, constitution 2.0.0): R2, R6, R12–R17 är uppdaterade. R18–R24 är nya
och gäller CMS, publicering, bilder, DJ-sidor, musik, omdömen och säkerhetskopior.

Besluten står i en fil per beslut i `research/` (issue #103, research R37 i
[002-arbetssatt](../002-arbetssatt/research/R37-arbetsflodet.md)), så att två PR:er bara krockar när de
ändrar samma beslut. Besluten om arbetssättet (R30, R32–R37) står i
[002-arbetssatt](../002-arbetssatt/research.md). Numren behålls, så att hänvisningar som
"research R33" fortsätter att gälla.

## Beslut

- [R1. Var prisberäkningen körs](./research/R01-prisberakningen.md)
- [R2. Sajtgenerator och frontend](./research/R02-sajtgenerator.md)
- [R3. Hosting och routning på AWS](./research/R03-hosting.md)
- [R4. Infrastruktur som kod](./research/R04-infrastruktur-som-kod.md)
- [R5. Lagring, retention och dubbletter](./research/R05-lagring.md)
- [R6. Mejlutskick, omförsök och larm](./research/R06-mejlutskick.md)
- [R7. Skydd mot spam och missbruk](./research/R07-spamskydd.md)
- [R8. Postnummer till kommun](./research/R08-postnummer.md)
- [R9. Prisregler som konfiguration och avrundning](./research/R09-prisregler.md)
- [R10. Ändrade prisregler mellan prisförslag och inskick](./research/R10-andrade-prisregler.md)
- [R11. Validering av indata](./research/R11-validering.md)
- [R12. Strukturerad data och validering i CI](./research/R12-strukturerad-data.md)
- [R13. Typsnitt och tredjepartsanrop](./research/R13-typsnitt.md)
- [R14. Språk och URL:er](./research/R14-sprak-och-url.md)
- [R15. Tester och CI](./research/R15-tester-och-ci.md)
- [R16. Kostnad (SC-007)](./research/R16-kostnad.md)
- [R17. Beroenden (constitution III)](./research/R17-beroenden.md)
- [R18. Val av headless CMS](./research/R18-headless-cms.md)
- [R19. Publiceringsflödet: från CMS till sajt (FR-028, FR-029)](./research/R19-publiceringsflodet.md)
- [R20. Bilder (FR-030, FR-040)](./research/R20-bilder.md)
- [R21. DJ-sidor, adresser och omdirigering](./research/R21-dj-sidor.md)
- [R22. Musik på DJ-sidorna (FR-037, FR-040)](./research/R22-musik.md)
- [R23. Omdömen (FR-039)](./research/R23-omdomen.md)
- [R24. Säkerhetskopior av innehållet](./research/R24-sakerhetskopior.md)
- [R25. Företagsuppgifter och faktureringsuppgifter (FR-041–FR-045)](./research/R25-foretagsuppgifter.md)
- [R26. Lokal synlighet och AI-synlighet (FR-046–FR-053, SC-008, SC-011)](./research/R26-synlighet.md)
- [R27. Domändriven design (constitution VIII)](./research/R27-domandriven-design.md)
- [R28. The Pragmatic Programmer (constitution VIII)](./research/R28-pragmatic-programmer.md)
- [R29. Testmiljö (beslut 2026-12-12)](./research/R29-testmiljo.md)
- [R31. Automatiska tester mot Sanity (beslut 2026-12-12)](./research/R31-tester-mot-sanity.md)
- [R38. Formuläret för bokningsförfrågan (beslut 2026-12-16)](./research/R38-formularet-for-forfragan.md)
- [R39. End-to-end-testerna i Firefox och tidsgränser för testerna (beslut 2026-12-17)](./research/R39-e2e-i-firefox.md)
- [R40. Feedback från demon av bokningen (beslut 2026-12-18)](./research/R40-feedback-fran-demon.md)
- [R41. DJ-mejlet som original att citera (beslut 2026-12-19)](./research/R41-mejlet-att-citera.md)
- [R50. Tillval och timmar i fri text (beslut 2026-12-21)](./research/R50-tillval-i-fri-text.md)
- [R51. Tak för bekräftelsemejlen (beslut 2026-12-21)](./research/R51-tak-for-bekraftelser.md)
- [R52. Klubb utan tillval (beslut 2026-12-21)](./research/R52-klubb-utan-tillval.md)
- [R53. Snävare behörigheter för driftsättningen (beslut 2026-12-22)](./research/R53-snavare-driftsattning.md)
- [R54. Skiva C av US3: villkor, cachning och omfång (beslut 2026-12-23)](./research/R54-skiva-c.md)
- [R55. Utrustningen på en egen sida (beslut 2026-12-23)](./research/R55-utrustning-egen-sida.md)
- [R57. IndexNow och Lighthouse-grinden (beslut 2026-12-24)](./research/R57-indexnow-och-lighthouse.md)
- [R61. Driftsättningen bygger från Sanity, med reserv (beslut 2026-12-29)](./research/R61-driftsattning-med-innehall.md)
- [R62. Domänen djpiggvar.se (beslut 2026-12-30)](./research/R62-domanen-djpiggvar-se.md)
- [R63. Skydd mot överbelastning och skenande kostnad (beslut 2027-01-01)](./research/R63-skydd-mot-overbelastning.md)
- [R64. Startsidan utan prisavsnitt (beslut 2027-01-02)](./research/R64-startsidan-utan-prisavsnitt.md)
- [R65. Större brödtext (beslut 2027-01-02)](./research/R65-storre-brodtext.md)
