# R1. Var prisberäkningen körs

Del av [research för 001-webbplats-pris-bokning](../research.md).

**Beslut**: Prislogiken finns bara på ett ställe, i Python på serversidan. Kalkylatorn i
webbläsaren anropar `POST /api/prisforslag` (med 250 ms debounce) och visar svaret. Utan
JavaScript skickas samma formulär som vanlig HTML-post och servern svarar med en renderad sida.

**Motivering**:
- Constitution II kräver att priset alltid räknas om på servern. Med en enda implementation kan
  priset på skärmen och priset i mejlet aldrig skilja sig åt (US2-2).
- Postnummertabellen (cirka 19 000 rader) behöver inte skickas till webbläsaren.
- Ägaren granskar en implementation och en testtabell, inte två.
- SC-001 (under 1 s) klaras varmt: Lambdan svarar på under 10 ms. Kall start räknades först till
  cirka 0,5–0,8 s, men mätningen i T057 gav 1,9 s. Efter T186 är den cirka 1,3–1,45 s i
  produktion. Se *Kall start* nedan (T186, T249).

**Alternativ som övervägdes**:
- *Dubbel implementation (TypeScript i webbläsaren och Python på servern) med gemensam testtabell*:
  ger omedelbar respons, men två implementationer att hålla i synk, och postnummerdata måste
  skickas till klienten.
- *Python i webbläsaren via Pyodide*: flera megabyte JavaScript och WebAssembly. Lighthouse-målet
  blir omöjligt.
- *Allt i TypeScript (Node-Lambda)*: går emot projektets val av Python och ägarens lärandemål.

## Kall start (T186, 2026-12-15)

**Beslut** (ägaren 2026-12-15): API-Lambdan får 1769 MB minne, och Lambdapaketet får
förkompilerade `.pyc`-filer för Python 3.13, hash-baserade utan kontroll (PEP 552).

**Var tiden gick** (512 MB, mätt i teststacken, siffrorna i `docs/drift.md` §5):
- Uppstarten, cirka 650–800 ms, var nästan bara kompilering. Paketet saknade `.pyc`, och
  `/var/task` är skrivskyddad, så Python kompilerade djpiggvar, Pydantic och Jinja2 vid varje
  kall start. Lokalt tar importen 0,70 s utan `.pyc` och 0,16 s med.
- Första anropet, cirka 500 ms, var DynamoDB-klienten och den första anslutningen för
  räknaren, med en tredjedels processorkärna. Beräkningen och filerna tar under 10 ms.
- Mer minne ändrar inte uppstarten, som redan får full processor, men första anropet går
  från cirka 0,5 s till 0,17 s.

**Resultat**: båda åtgärderna tillsammans ger 0,82–0,88 s i klienten vid kall start, mot
1,63–1,90 s förut. Med kalkylatorns 250 ms blir det cirka 1,1 s, alltså fortfarande cirka 0,1 s
över SC-001. Varma anrop klaras med god marginal.

**Det som återstår av uppstarten** (cirka 425 ms, importprofil i Lambdan): boto3 cirka 140 ms,
varav 100 ms är `boto3.compat` och s3transfer, som adaptrarna inte behöver. Pydantic tar
cirka 130 ms och behövs för valideringen. Jinja2 tar cirka 45 ms och behövs bara för
HTML-svaren.

**Prövat och återställt** (2026-12-16): DynamoDB-adaptrarna skapade klienten med botocore
direkt, och Jinja2 och `boto3.dynamodb.types` laddades först när de behövdes. Uppstarten gick
från cirka 425 ms till cirka 375 ms, men i klienten syntes ingen säker skillnad, eftersom nätet
varierade mer (0,79–1,05 s, fem kalla starter). botocore står själv för en stor del av tiden.
Ändringen krävde `importlib.import_module` för att komma förbi Ruffs regel mot importer inne i
funktioner, och vinsten vägde inte upp den krångligare koden.

**Avvikelse från SC-001** (ägaren 2026-12-16): kall start på cirka 1,1 s i teststacken, med kalkylatorns
250 ms inräknade, godtas tills vidare. Varma anrop klaras med god marginal. Av de 0,82–0,88 s
i klienten går cirka 0,6 s till uppstarten och första anropet i Lambdan. Resten, cirka 0,25 s,
är nätet, CloudFront, API Gateway och Lambdas start av miljön före uppstarten. Det som går att
påverka i koden är främst importen av Pydantic. Nästa steg, om det behövs, är förvärmning när
besökaren fokuserar kalkylatorn (se nedan).

I produktion (T249, 2026-12-16, tre kalla starter, `docs/drift.md` §5) tog Lambdan lika lång tid
som i teststacken, cirka 0,63 s, men tiden utanför Lambdan var 0,44–0,57 s. Med kalkylatorns
250 ms blir kall start cirka 1,3–1,45 s mätt med `curl`, som öppnar en ny anslutning för varje
anrop. En besökare som redan har laddat sidan har en öppen anslutning och väntar troligen något
kortare. **Ägarens beslut 2026-12-17**: prestandan godtas som den är, utan fler mätningar. Ägaren
vill pröva den själv innan något nytt beslutas om förvärmning eller en anteckning om SC-001 i
spec.md. Avvikelsen står kvar tills ägaren tar upp frågan igen.

**Kostnad** (konstitutionen VII, SC-007): ett varmt anrop tar 6–9 ms, och en kall start cirka
0,6 s. Även med 3,5 gånger så mycket minne ryms trafiken med god marginal i Lambdas gratisnivå
(400 000 GB-sekunder i månaden).

**Alternativ som övervägdes**:
- *Provisioned concurrency* och *SnapStart*: tar bort den kalla starten men kostar pengar
  utanför gratisnivån.
- *Schemalagt anrop som håller en instans varm*: hjälper inte när fler instanser startas.
- *Förvärmning när besökaren fokuserar kalkylatorn*: döljer den kalla starten, men är ett nytt
  beteende i webbläsaren. Att ta bort onödiga importer räckte inte (se *Prövat och återställt*),
  så förvärmning är nästa steg om avvikelsen inte ska stå kvar.
