# Ordlista för DJ Piggvar

Domänspråket som används i spec, kod, tester och gränssnitt (constitution VIII). Ett nytt
begrepp läggs in här i samma PR som det införs. Kodnamn skrivs utan å, ä och ö.

| Begrepp | Kodnamn | Kontext | Typ | Betydelse |
|---------|---------|---------|-----|-----------|
| Prisregler | `Prisregler` | Prissättning | Värdeobjekt | Alla regler för priset: grundpaket, timpris, tillval, moms och resezoner. Läses från `config/prisregler.toml` |
| Prisversion | `prisversion` | Prissättning | Värde | De första 12 tecknen av SHA-256 av prisreglerna. Visar om reglerna har ändrats |
| Grundpaket | `grundpaket` | Prissättning | Begrepp | DJ, DJ-bänk och 3 timmars spelning. Ingår alltid. För klubb DJ och 4 timmar utan DJ-bänk (FR-060) |
| Radtext | `Radtext` | Prissättning | Värdeobjekt | Text-id, antal och ingående timmar för en rad i prisförslaget, så att webbplatsen och mejlen skriver raden lika, till exempel "1 extra timme" (`radtext_for`) |
| Eventtypregler | `Eventtypregler` | Prissättning | Värdeobjekt | Egna regler för en eventtyp: grundpaket, om tillval får väljas och resezoner, som ersätter de allmänna. I dag bara klubb (FR-060) |
| Extra timme | `extra_timmar` | Prissättning | Begrepp | Varje timme utöver de som ingår i grundpaketet |
| Tillval | `Tillval` | Prissättning | Värdeobjekt | Utrustning som kunden kan välja till, med eller utan fast pris |
| Tillvalstext | `Tillvalstext` | Innehåll | Värdeobjekt | Beskrivning och valfritt foto för ett tillval, redigeras i CMS:et (`tillval_text`, FR-050). Priset finns aldrig där |
| Tillvalsbeskrivning | `Tillvalsbeskrivning` | Webbplats | Värdeobjekt | Webbplatsens kopia av en tillvalstext: texten och det valfria fotot, färdiga att visa i kalkylatorn. Finns så att API:t, som renderar samma sida, aldrig importerar Innehåll (FR-031) |
| Foto | `Foto` | Webbplats | Värdeobjekt | Ett foto färdigt att visa: bildens namn utan storlek och ändelse, och alternativtexten |
| Kräver | `kraver` | Prissättning | Regel | Att ett tillval bara kan väljas tillsammans med ett annat (baslåda kräver toppar) |
| Utlöser frakt | `utloser_frakt` | Prissättning | Regel | Att ett tillval räknas som utrustning som ger fraktkostnad till Göteborgsregionen |
| Resezon | `Zon` | Prissättning | Värdeobjekt | Ett område med samma resekostnad: Linköping, Östergötland, Göteborgsregionen, Övriga Sverige. En eventtyp med egna regler har egna zoner, för klubb också Göteborg och Mölndal (FR-060). Heter "Prisområde" i DJ-mejlet, som kunden läser (US2-14) |
| Kommunkoppling | `Kommunkoppling` | Prissättning | Värdeobjekt | Uppslag från postnummer till kommunkod, och från kommunkod till kommunens namn (T241) |
| Kommunkod | `kommunkod` | Prissättning | Värde | SCB:s fyrsiffriga kod, eller `okänd` |
| Prisförfrågan | `Prisforfragan` | Prissättning | Värdeobjekt | Besökarens val: eventtyp, datum, starttid, timmar, postnummer och tillval |
| Prisförslag | `Prisforslag` | Prissättning | Värdeobjekt, publicerat språk | Uträknade prisrader, moms, totalsumma och märkningar. Aldrig bindande |
| Prisrad | `Prisrad` | Prissättning | Värdeobjekt | En rad i prisförslaget: grundpaket, extra timmar, ett tillval eller resa |
| Exklusive resa | `exklusive_resa` | Prissättning | Märkning | Resekostnaden lämnas i DJ Piggvars svar |
| Exklusive tillval | `exklusive_tillval` | Prissättning | Märkning | De valda tillvalen utan pris, i prisreglernas ordning. Varje ger märkningen "exklusive <tillval>" med tillvalets namn i märkningen (`tillval_i_markning`), till exempel "exklusive rökmaskin" |
| Kräver kompletterande offert | `kraver_kompletterande_offert` | Prissättning | Märkning | Prisförslaget saknar ett belopp (resa eller tillval). I DJ-mejlet står det för kunden som "Priset är inte komplett …" och i ämnet "[Pris kompletteras i svaret]" (US2-4) |
| Visa rad | `visa_rad` | Prissättning | Regel | Om resezonen får en resarad i prisförslaget. Falskt för Linköping, där resan alltid ingår |
| Fältfel | `Faltfel` | Prissättning | Värdeobjekt | Ett fel i ett fält i prisförfrågan, med id för felmeddelandet i språkfilen |
| Ogiltig prisförfrågan | `OgiltigPrisforfragan` | Prissättning | Undantag | Prisförfrågan bryter mot en eller flera regler, med alla fältfel. Inget prisförslag räknas ut |
| Prisberäkning | `Prisberakning` | Prissättning | Användningsfall | Kontrollerar prisförfrågan och räknar ut prisförslaget. Används av API:t och förfrågningarna |
| Prisvisning | `Prisvisning` | Webbplats | Värdeobjekt | Prisförslaget med färdiga texter från språkfilen, som sidan och API:ts HTML-svar visar |
| Kalkylatorläge | `Kalkylatorlage` | Webbplats | Värdeobjekt | Besökarens val, prisvisningen och felen, när kalkylatorn renderas på servern |
| Begränsning | `Begransning` | Delad kärna | Port | Räknar anrop per avsändare och tidsfönster (FR-018). En regel, till exempel `pris_ip_timme`, anger högsta antal |
| Klocka | `Klocka` | Delad kärna | Port | Ger aktuell tidpunkt i UTC. Användningsfallen frågar den i stället för att läsa systemklockan, så att tester kan styra tiden |
| Systemklocka | `Systemklocka` | Delad kärna | Adapter | Porten `Klocka` mot datorns klocka. Ger tiden nu i UTC (T070) |
| Filutkorg | `FilUtkorg` | Utskick | Adapter | Porten `MejlSandare` för den lokala servern: sparar mejlen som `.eml` i `dist-dev/utkorg/` i stället för att skicka dem (T078) |
| Bokningsförfrågan | `Bokningsforfragan` | Förfrågningar | Aggregat | En förfrågan med kontakt, event, eventuell fakturering och ett omräknat prisförslag. Inte en bokning |
| Referens | `Referens` | Förfrågningar | Värdeobjekt | `DP-` och sex tecken, till exempel `DP-7K3M9Q` |
| Kontaktuppgifter | `Kontaktuppgifter` | Förfrågningar | Värdeobjekt | Namn, e-post, telefon och kundtyp |
| Kundtyp | `kundtyp` | Förfrågningar | Värde | `privat` eller `foretag` |
| Faktureringsuppgifter | `Faktureringsuppgifter` | Förfrågningar | Värdeobjekt | Företagsnamn, organisationsnummer, fakturaadress, referens och e-post för faktura. Krävs för företag |
| Organisationsnummer | `Organisationsnummer` | Delad kärna | Värdeobjekt | `NNNNNN-NNNN` med giltig kontrollsiffra |
| Eventuppgifter | `Eventuppgifter` | Förfrågningar | Värdeobjekt | Eventtyp, datum, starttid, timmar, postnummer, tillval, adress, antal gäster och fritext. De sex första är desamma som i prisförfrågan |
| Förfrågningsuppgifter | `Forfragningsuppgifter` | Förfrågningar | Värdeobjekt | Det besökaren fyllde i: kontaktuppgifter, faktureringsuppgifter för företag, eventuppgifter och samtycke |
| Omräknat pris | `OmraknatPris` | Förfrågningar | Värdeobjekt | Prisförfrågan, prisförslaget som servern räknade om vid inskicket och den gällande prisversionen |
| Inskick | `Inskick` | Förfrågningar | Värdeobjekt (tillämpning) | Formulärets innehåll, kontrollerat till formen men ännu inte mottaget. Har även den visade summan, prisversionen och honeypot-fältet |
| Raderingsdatum | `radera_efter` | Förfrågningar | Värde | Eventdatum plus 12 månader. Då raderas förfrågan |
| Möjlig dubblett | `mojlig_dubblett`, `MojligDubblett` | Förfrågningar | Regel | En förfrågan med samma e-post och samma event inom 10 minuter. Inget sparas förrän besökaren har svarat ja på frågan om att skicka den också (FR-056) |
| Skicka igen | `skicka_igen` | Förfrågningar | Värde | Referensen i frågan om möjlig dubblett som besökaren har svarat ja på. Förfrågan sparas bara om dubblettnyckeln fortfarande pekar på den |
| Dubblettnyckel | `dubblettnyckel` | Förfrågningar | Värde | `DUBBLETT#` och SHA-256 av e-post, datum, starttid, timmar, postnummer och tillval, normaliserade. Raderas efter 10 minuter |
| Honeypot | `ar_honeypot_ifylld`, `HoneypotIfylld` | Förfrågningar | Regel | Det dolda fältet `webbplats`. Är det ifyllt är inskicket spam: svaret ser lyckat ut, men inget sparas eller skickas. `HoneypotIfylld` har det uträknade prisförslaget, som det falska kvittot visar |
| Avsändare | `Avsandare` | Förfrågningar | Värdeobjekt (tillämpning) | IP-adressen och e-postadressen som begränsningarna för förfrågningar räknar på |
| Förfrågningsarkiv | `ForfraganRepository` | Förfrågningar | Port | Sparar en bokningsförfrågan villkorat tillsammans med dubblettnyckeln, och läser en gällande dubblettnyckel (research R5). Sparandet ger `Sparad`, `ReferensenFinns` (nytt försök med ny referens) eller `MojligDubblett` |
| Mottagen | `Mottagen` | Förfrågningar | Utfall | Förfrågan är sparad. Har referensen och det omräknade prisförslaget. Andra utfall av `ta_emot_forfragan` är `OgiltigtEvent`, `HoneypotIfylld`, `MojligDubblett`, `Begransad` och `PrisAndrat` |
| Ogiltigt event | `OgiltigtEvent` | Förfrågningar | Utfall | Priset gick inte att räkna ut, till exempel för ett postnummer som inte finns. Har fältfelen (`Faltfel`). Prövas först, före honeypot, dubblettnyckeln och begränsningarna. Inget sparas (T223) |
| Begränsad | `Begransad` | Förfrågningar | Utfall | En begränsning stoppade inskicket (`overskriden_regel`). Inget sparas (FR-018) |
| Pris ändrat | `PrisAndrat`, `pris_andrat` | Förfrågningar | Utfall | Det omräknade priset skiljer sig från det visade. Har det nya prisförslaget. Inget sparas (research R10) |
| Tack-sidan | `tack` | Webbplats | Sida | Bekräftelsen med referensnumret som API:t visar efter en förfrågan utan JavaScript. `noindex`. Vid honeypot visas den med en nyskapad referens som inte sparas (US2-7) |
| Utrustning | `utrustning` | Webbplats | Sida | Sidan `/utrustning/` som beskriver grundpaketet och varje tillval med text, foto och pris inklusive moms, i kalkylatorns ordning (US3-13, FR-050, research R55) |
| Prisavsnitt | `prisavsnitt` | Webbplats | Gränssnitt | Prismodellen och serviceområdet i klartext på Pris och boka, med beloppen och klubbens villkor från prisreglerna (FR-022) |
| Eventtypsida | `eventtyp`, `eventtypssidor` | Webbplats | Sida | En sida per eventtyp, till exempel `/brollop/`, med egen text och en länk till kalkylatorn med eventtypen förvald. Adressen är fast i koden (US3-4) |
| Menyknapp | `dp-menu`, `navigation.meny` | Webbplats | Gränssnitt | Knappen "Meny" i sidhuvudet som visar huvudmenyn på en skärm smalare än 720 px, även utan JavaScript. Knappen till prisräknaren syns hela tiden (US3-12) |
| Sidan för möjlig dubblett | `mojlig_dubblett` | Webbplats | Sida | Frågan om möjlig dubblett utan JavaScript, med den första förfrågans referensnummer och tid. Knappen ja skickar formuläret igen med `skicka_igen`. `noindex` (FR-056, T219) |
| Förfrågan mottagen | `ForfraganMottagen` | Förfrågningar | Domänhändelse | En förfrågan har sparats. Startar utskicken |
| Mejlutskick | `Mejlutskick` | Utskick | Entitet | Ett mejl till DJ Piggvar eller besökaren, med status `vantar`, `skickat` eller `misslyckat`. En bekräftelse över taket för bekräftelser har `over_taket` och skickas aldrig (FR-059) |
| Bekräftelse | `bekraftelse` | Utskick | Begrepp | Mejlet till besökaren om att förfrågan har tagits emot |
| Taket för bekräftelser | `bekraftelser_dygn`, `over_taket` | Förfrågningar | Regel | Högst 30 bekräftelser per dygn för hela sajten (FR-059). En förfrågan över taket sparas med `mejl_besokare = over_taket`: DJ Piggvar får sitt mejl, besökaren ingen bekräftelse, och ett larm går |
| Sida | `Sida` | Innehåll | Värdeobjekt | Redaktionellt innehåll för en fast sida |
| Eventtyp | `Eventtyp` | Innehåll, Prissättning | Värdeobjekt | Bröllop, företagsfest, födelsedag, student, klubb eller privatfest. Samma id i båda kontexterna. I Innehåll är det också eventtypsidans dokument: sidans fält plus `kort_text`, som visas i listor och i `llms.txt` |
| Område | `Omrade` | Innehåll | Värdeobjekt | Redaktionellt innehåll för en områdessida, kopplad till en resezon |
| Fakta | `Fakta` | Innehåll | Värdeobjekt | Verifierbara uppgifter om verksamheten: högst fyra siffror och kunder som har godkänt att logotypen visas. Bara verkliga uppgifter. Avsnittet visas inte utan innehåll (FR-051, research R55) |
| Siffra | `Siffra` | Innehåll | Värdeobjekt | En verklig siffra i fakta, med värde och etikett, till exempel "120" och "bröllop sedan 2015" (FR-051) |
| Kund | `Kund` | Innehåll | Värdeobjekt | En kund i fakta med namn och logotyp. Bygget stoppas om kunden inte har godkänt att logotypen visas (`tillstand`, FR-051) |
| Områdessida | `omrade` | Webbplats | Sida | Sidan för ett område, till exempel `/dj-linkoping-och-ostergotland/`, med egen text på minst 250 ord, resekostnaden och ett prisexempel inklusive moms från prisreglerna (FR-046) |
| Begränsad rik text | `rik_text` | Webbplats | Värdeobjekt | Redaktionell text med bara stycken, fetstil, länkar och punktlistor (`contracts/innehallsmodell.md`). Bygget skriver ut texten på nytt och stoppas av allt annat |
| Bokningsvillkor | `Bokningsvillkor` | Innehåll | Värdeobjekt | Villkoren för en bokning, med texten och datumet de gäller från (`galler_fran`), som också står i bekräftelsemejlet (FR-048) |
| Senast uppdaterad | `senast_uppdaterad` | Webbplats | Värdeobjekt | Datumet en sida senast ändrades: det senaste av dokumentets datum, faktans och tillvalstexternas datum när sidan visar dem, och prisreglernas senaste commit för sidorna med genererade priser. Samma datum står i `dateModified` (med klockslaget 00.00 och tidszon) och i sitemapens `<lastmod>` (FR-052, research R26, R54 och R64) |
| IndexNow-nyckel | `indexnow_nyckel` | Webbplats | Värde | Den offentliga nyckeln som visar för IndexNow att anmälan kommer från sajten. Står i `config/indexnow.toml` och publiceras som `/<nyckel>.txt` (FR-053, research R57 punkt 2) |
| Ändrade adresser | `andrade_adresser` | Webbplats | Begrepp | Sidorna som är nya eller har ett annat `<lastmod>` än i den driftsatta sitemapen. De skickas till IndexNow efter driftsättningen (FR-053, research R57 punkt 1) |
| Ögonblicksbild | `Ogonblicksbild` | Innehåll | Adapter | Innehållet som JSON-filer i repot, en innehållskälla som bygget läser utan CMS:et. I dag sajtens källa och testernas testdata (`INNEHALL=ogonblicksbild`) |
| Dokumentkälla | `Dokumentkalla` | Innehåll | Adapter | Det som ögonblicksbilden och Sanity-källan har gemensamt: översättningen från dokumentens form till domänens värdeobjekt och felreglerna (FR-029). Varje källa hämtar bara sina dokument |
| Sanity-källa | `SanityKalla` | Innehåll | Adapter | Innehållskällan som hämtar publicerade dokument från Sanity med GROQ (`INNEHALL=sanity`). Ett skyddslager: svaret görs om till domänens värdeobjekt, och fel ger byggfel med dokumentets namn och fältets etikett (FR-029) |
| Tillgång | `Tillgang` | Innehåll | Värdeobjekt | En bildfil i Sanity, med id:t `image-<id>-<B>x<H>-<ändelse>`. Originalets bredd och höjd läses ur id:t |
| Sanity-bild | `Sanitybild` | Innehåll | Värdeobjekt | En bild från Sanity i sidans bildformat, med redaktörens beskärning och hotspot. Har bildens namn och de bredder den räcker till (research R20) |
| Bildformat | `Bildformat` | Innehåll | Värdeobjekt | Sidans format för en bild: 16:9 för bakgrundsbilder, sektionernas bilder och tillvalsfoton, 4:3 för DJ-foton. Följer av fältet bilden står i. Kundernas logotyper har inget bildformat: de visas hela med sina egna proportioner (`Bild.proportioner`) |
| Bildvariant | `Variant` | Innehåll | Värdeobjekt | En bild i en bredd och ett filformat (AVIF, WebP eller JPEG, och för logotyper WebP eller PNG), sparad som `<bildens namn>-<bredd>.<format>` i `dist/bilder/`. Bildens namn är tillgångens id och bildformatet, till exempel `<id>-16x9`, med åtta tecken av bildcachens nyckel till (`<id>-16x9-<nyckel>`) när redaktören har beskurit bilden eller satt en hotspot. En logotyp, som visas hel, heter bara `<id>` |
| Bildcache | – | Innehåll | Begrepp | Katalogen `build/bildcachen/` med bildvarianter som redan har hämtats från Sanitys bild-API, så att en publicering inte hämtar oförändrade bilder igen. Sparas mellan körningarna av `publicera.yml` med `actions/cache` (research R20). Bygget tar bort katalogerna som ingen bild i innehållet använder längre (T385) |
| Hämtat innehåll | `HamtatInnehall` | Innehåll | Värdeobjekt | Innehållet som bygget hämtade från Sanity, i ögonblicksbildens form, och bilderna i det. Sparas i `build/innehall/`, så att bygget och sajttesterna använder samma innehåll (T383) |
| Redigerare | – | Innehåll | Roll | En person som loggar in i Sanity Studio och ändrar innehållet, till exempel ägaren eller en DJ (US4) |
| Utkast | – | Innehåll | Begrepp | Ett sparat men opublicerat dokument i Sanity (id med prefixet `drafts.`). Bygget hämtar aldrig utkast (US4-2) |
| Testprojekt | – | Innehåll | Begrepp | Sanity-projektet `djpiggvar-test`, med samma schema som produktionen och påhittat innehåll, som testerna och testmiljön använder (research R31) |
| DJ-profil | `DjProfil` | Innehåll | Värdeobjekt | En DJ:s presentation. Kan inte bokas för sig |
| DJ-sida | `dj` | Webbplats | Sida | Sidan för en DJ, `/dj/<slug>/`, med DJ-profilen som `ProfilePage` och `Person`. Saknar pris och boka-knapp (FR-034, FR-035) |
| Slug | `slug` | Innehåll | Värde | Den del av adressen som pekar ut en DJ-sida, skapad från namnet med bara `a-z`, `0-9` och `-`. Ska inte ändras efter publicering (research R21) |
| Omdirigering | `omdirigeringar` | Webbplats | Begrepp | En adress till en DJ-sida som har försvunnit sedan föregående driftsättning leds till Om oss med 301. Omdirigeringarna ligger i `omdirigeringar.json` i sajtens bucket och läggs bara till (US4-7, research R21) |
| Mix | `Mix` | Innehåll | Värdeobjekt | En mix eller spellista hos en musiktjänst |
| Omdöme | `Omdome` | Innehåll | Värdeobjekt | Ett verkligt omdöme med källa, datum och kundens godkännande |
| Fråga | `Fraga` | Innehåll | Värdeobjekt | En vanlig fråga med svar och ämne |
| Ämne | `amne`, `AMNEN` | Innehåll | Värdeobjekt | Det en fråga besvarar, ett av ämnena i FR-047. Bygget stoppas om ett ämne saknar en publicerad fråga |
| Platshållare | `platshallare` | Webbplats | Värdeobjekt | En plats i redaktionell text som bygget fyller i: `{pris:…}` från prisreglerna (prisplatshållare, FR-032), `{kontakt:svarstid}` från språkfilen och `{foretag:f_skatt}` från företagsuppgifterna (research R26, T339). En platshållare med fel form stoppar bygget |
| Företagsuppgifter | `Foretagsuppgifter` | Företaget | Värdeobjekt | Zappiamo AB:s uppgifter som visas på sajten och i mejlen |
| Publicering | `publicering` | Webbplats | Process | Att bygga, kontrollera och driftsätta sajten efter en ändring i kod eller innehåll. Efter en ändring i Sanity görs den av arbetsflödet `publicera.yml`, som en webhook startar (research R19) |
| Innehållsfel | `FelIInnehall` | Innehåll | Fel | Publicerat innehåll som inte klarar byggets kontroller, till exempel ett tomt obligatoriskt fält. Meddelandet har dokumentets namn och fältets svenska etikett, och bygget stoppas (FR-029) |
| Publiceringsfel | `publiceringsfel` | Webbplats | Händelse | En publicering som stoppas av ett innehållsfel eller en annan kontroll. Föregående version ligger kvar, och ett mejl på svenska med felet går till mottagarna i `PUBLICERING_MOTTAGARE` (US4-5, research R19) |
| Innehållsreserv | `reserv`, `sanity-svaret.json` | Webbplats | Värdeobjekt | Det senast fungerande innehållet från Sanity, som en driftsättning av kod använder när det senaste innehållet inte går att bygga eller Sanity inte svarar (FR-029, research R61) |
| Trafikvakt | `trafikvakt` | Trafikvakt | Begrepp | Kontrollen var femte minut av trafiken till sajten, som larmar och vid en attack stänger den (FR-062) |
| Trafikgräns | `Trafikgrans` | Trafikvakt | Värdeobjekt | Ett antal anrop och en datamängd under en timme eller ett dygn som ger larm eller stopp (`config/trafikvakt.toml`) |
| Nödstopp | `Nodstopp`, `nodstopp` | Trafikvakt | Värdeobjekt | Trafikvakten stänger produktionen och testmiljön när en gräns för stopp är nådd. Bara ägaren öppnar igen |
| Sajt | `Sajt` | Trafikvakt | Värdeobjekt | Produktionen eller testmiljön, med adressen och id:t för distributionen i CloudFront. Den är öppen eller stängd |
| Trafik | `Trafik`, `Matpunkt` | Trafikvakt | Värdeobjekt | Antalet anrop och datamängden under en tid. En mätpunkt är trafiken under en minut |
| Nådd gräns | `NaddGrans` | Trafikvakt | Värdeobjekt | En gräns för stopp som är nådd, med trafiken som nådde den. Står i mejlet till ägaren |
| Misslyckad stängning | `MisslyckadStangning` | Trafikvakt | Värdeobjekt | En sajt som inte gick att stänga och därför fortfarande är öppen, med orsaken (US7-9) |

## Arbetssättet

Begrepp för arkitekturgrinden (spec 002 US4, research R42), testtäckningen (spec 002 US5,
research R43), text från betrodda avsändare (spec 002 US6, research R48), etiketten
`konflikt` (research R33, R37 punkt 4), skyddet för autonoma sessioner (research R34) och CI för en
push med bara dokument (spec 002 US1, research R66). De hör till utvecklingen, inte till domänen.

| Begrepp | Kodnamn | Betydelse |
|---------|---------|-----------|
| Arkitekturgrind | `arkitekturgrind` | Kontrollen som jämför arkitekturmåtten med baslinjen och fallerar när något blir sämre |
| Baslinje | `config/arkitektur-baslinje.json` | De godkända måtten och trösklarna. Ändras bara med motivering och är skyddad för autonoma sessioner |
| Fan-in | `fan_in` | De kontexter som importerar en kontext |
| Fan-out | `fan_out` | De kontexter som en kontext importerar |
| Publicerad modul | `<kontext>/__init__.py` | Det enda andra kontexter får importera från en kontext |
| Kompositionsrot | `ingangar` | Kopplar ihop användningsfall och adaptrar. Räknas inte som kontext i måtten |
| Ändringsfrekvens | `andringsfrekvens` | Antalet commits som har ändrat en fil i historikens fönster |
| Par som ändras ihop | `par` | Två filer i olika kontexter som har ändrats i samma commit minst så ofta som tröskeln anger |
| Undantag | `undantag` | Ett kontextpar vars nya par som ändras ihop grinden hoppar över så länge en user story har uppgifter kvar. Kräver ägarens beslut (research R42 punkt 16) |
| Spår | `spar` | Anropen mellan kontexternas publicerade moduler när ett scenarios tester körs |
| Historikens fönster | `fonster` | De senaste commitarna som historiken räknar, utan avbockningarna och merge-commits. Grenens commits som inte finns på `main` räknas som en |
| Tröskel för par | `min_commits_par` | Hur många gemensamma commits som gör två filer i olika kontexter till ett par |
| Tröskel för testfiler | `min_commits_testfil` | Hur många commits som gör en testfil ofta ändrad |
| Ofta ändrad testfil | `ofta_andrade_testfiler` | En testfil som har ändrats i minst så många commits som tröskeln. Står bara i rapporten |
| Testnivå | `niva` | En mapp under `tests/`: `unit`, `integration`, `arkitektur`, `infra`, `innehall`, `sajt` eller `e2e` |
| Täckning | `tackning` | Andelen rader och grenar som testerna kör, per källa (`src/djpiggvar/`, `scripts/`, `frontend/src/`), per testnivå och totalt |
| Täckningsdata | `.tackning/<niva>.coverage` | Täckningen från en testnivå, som `make test`, `make sajttest` och `make e2e` skriver och `make tackning` slår ihop. Checkas inte in |
| Täckningsgrind | `tackningsgrind` | Kontrollen som fallerar när den totala täckningen för `make test` och `make sajttest` är lägre än täckningens baslinje |
| Täckningens baslinje | `config/tackning-baslinje.json` | Den godkända totala täckningen. Ändras bara med motivering och är skyddad för autonoma sessioner |
| Scenariomärkning | `@pytest.mark.scenario` | Märkningen som kopplar ett test till ett acceptansscenario med specens nummer och scenariots id, till exempel `("002", "us4_s1")` |
| Kravmatris | `kravmatris` | Rapporten över acceptansscenarier och FR-krav med tester per nivå, bevis, luckor, avvikelser och täckning per scenario |
| Lucka | `lucka` | Ett scenario utan märkt test, eller ett FR-krav som inget scenario nämner |
| Avvikelse | `avvikelse` | Ett test vars märkning eller namn inte stämmer med specen eller med varandra |
| Kravmatrisgrind | `kravmatrisgrind` | Kontrollen som fallerar vid en avvikelse eller ett scenario utan test som inte står i matrisens baslinje |
| Matrisens baslinje | `config/kravmatris-baslinje.json` | De kända luckorna bland scenarierna. Får bara bli färre, ändras bara med motivering och är skyddad för autonoma sessioner |
| Betrodd avsändare | `config/betrodda.toml` | En avsändare på GitHub vars issues, PR-texter och kommentarer agenterna agerar på: ägaren, `dj-piggvar-agent[bot]` och `github-actions[bot]` med en känd markör. Skyddad för autonoma sessioner |
| Verktygsbot | `verktygsbotar` | En bot vars text utelämnas som annan obetrodd text, men som inte gör att agentgranskningen hoppas över, i dag `codescene-access[bot]` (research R48 punkt 1) |
| Känd markör | `markorer` | Början av en kommentar från `github-actions[bot]` som gör den betrodd, till exempel markören för måtten |
| Betrodd text | `betrodd_text` | En issue eller PR som den läses med `scripts/betrodd_text.py`, där text från andra än de betrodda avsändarna är utelämnad |
| Publiceringsjobb | `publicera` | Ett jobb i CI som publicerar bilder och skriver kommentarer ur ett annat jobbs resultat, med skripten från `main` och utan PR:ens kod |
| Research-krock | `research_krockar` | En PR lägger till ett beslut i `specs/*/research/` med ett R-nummer som redan har tagits på `main`. `scripts/konflikter.py` märker PR:en med etiketten `konflikt`, som vid en krock med uppgifts-id (T231, T328) |
| Dokument (i CI) | `ar_dokument` | En `.md`-fil i `specs/` eller `docs/`, eller `CLAUDE.md` i repots rot. Inte ett dokument i Sanity, och inte andra `.md`-filer, till exempel i `.claude/` (research R66 punkt 3) |
| Den gröna commiten | `GronCommit` | PR:ens senaste commit där CI körde allt och de krävda jobben blev gröna. Har bara dokument ändrats sedan den kör CI bara kontrollerna för dokument (research R66 punkt 3) |
| Överkatalog | `OVERKATALOGER` | En katalog med något skyddat under sig, till exempel `config/`. Den ska stå kvar i en autonom session, men oskyddade filer i den går att skriva (research R34 punkt 3) |
