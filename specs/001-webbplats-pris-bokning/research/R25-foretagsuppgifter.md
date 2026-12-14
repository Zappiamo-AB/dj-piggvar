# R25. Företagsuppgifter och faktureringsuppgifter (FR-041–FR-045)

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**:
- Zappiamo AB:s uppgifter ligger i **`config/foretag.toml`** i repot, inte i CMS:et. Filen
  valideras i CI och när Lambdan startar: alla fält i FR-042 är obligatoriska,
  organisationsnumret har formen `NNNNNN-NNNN` och rätt kontrollsiffra (Luhn), och
  momsregistreringsnumret är `SE` + organisationsnumrets tio siffror + `01`. Saknas något
  stoppas bygget (FR-044).
- Samma fil används av mallarna (sidfot, Kontakt, Integritet), av JSON-LD och av mejlen i
  Lambdan. Det är det enda stället där uppgifterna finns.
- Organisationsnumret från företagskunder kontrolleras på samma sätt (form och Luhn, i
  `gemensamt/doman/organisationsnummer.py`). Systemet slår inte upp numret hos Bolagsverket. Fakturaadressen
  är en fritext på högst 300 tecken.
- Integritetssidans text är redaktionell och ligger i CMS:et, men mallen lägger in uppgifterna om
  den personuppgiftsansvarige från `foretag.toml` och lagringstiden från koden. Listan över
  leverantörer som behandlar uppgifter (AWS för förfrågningar och mejl, Sanity för DJ:arnas
  uppgifter och omdömen) finns i `foretag.toml` så att den granskas i PR:er. GitHub står inte
  med: besökarnas och kundernas uppgifter når aldrig repot, eftersom testdata är fiktiv (T019,
  T086). Commit-uppgifterna gäller teamet och hör till Zappiamos interna register, inte
  integritetssidan.

**Motivering**: Uppgifterna är juridiskt obligatoriska och ändras sällan. De behövs av Lambdan,
som inte får bero på CMS:et (R14). En ändring av organisationsnummer eller momsnummer ska gå
genom granskning, inte publiceras direkt av en redigerare.

**Alternativ som övervägdes**: Dokumentet `installningar` i CMS:et (Lambdan skulle bli beroende
av CMS:et, eller få en kopia som kan bli inaktuell), uppslag av organisationsnummer via
Bolagsverkets API (en extern tjänst för ett fel som DJ Piggvar ändå upptäcker när fakturan
ställs ut, YAGNI).
