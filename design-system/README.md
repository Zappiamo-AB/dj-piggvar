DJ Piggvar är Zappiamos DJ-tjänst: presentation av DJ:s, priskalkylator och bokning. Systemet bygger på Zappiamos visuella identitet (samma färger och typsnitt) men med mörkt läge som standard, för att kännas som en kväll på dansgolvet snarare än en konsultrapport.

## Använda systemet i kod

1. Läs in `tokens.css` (CSS-variabler för färger, spacing, radier, typsnitt och textklasser) och sedan `components/bundle.css` (komponentklasser med prefixet `dp-`, och Google Fonts).
2. Sätt `class="dp"` på `<body>` eller appens rot. Temat styrs med `data-theme="klubb"` (mörkt, standard) eller `data-theme="dag"` (ljust) på `<html>`.
3. Använd alltid variablerna, aldrig hex-värden direkt: `color: var(--ink)`, `padding: var(--space-5)`.
4. Komponenterna är ren HTML + CSS. Bygg dem som egna komponenter i ditt ramverk med samma klassnamn och markup som i förhandsvisningarna.

## Version 1 av sajten

Kunden bokar DJ Piggvar, inte en enskild DJ, och sajten visar ingen tillgänglighet. Varje förfrågan
besvaras manuellt. Därför gäller detta i version 1:

- BookingForm har tre steg (Event, Kontakt, Granska) och inget DJ- eller datumsteg.
- Calendar används som vanlig datumväljare utan lediga och bokade dagar.
- DJCard visas på Om oss utan statusbricka, frånpris och boka-knapp.
- Statusbrickorna `dp-badge--free`, `--few` och `--booked` och kalenderns tillgänglighetslägen
  ligger kvar för en framtida version med kalenderkoppling, men används inte nu.
- Samma pris gäller för alla DJ:ar. Ljud och ljus är tillval, de ingår inte i grundpaketet.
- Varje DJ har en egen sida (`DJProfile`) med mixar (`MixCard`). Mixspelare laddas först när besökaren klickar, och ingen sida kontaktar en annan tjänst innan dess.
- Sajten har vanliga frågor (`FAQ`), omdömen med källa och datum (`Review`), beskrivning av utrustningen (`Equipment`), verkliga siffror och kundlogotyper (`Facts`) och en sidfot med företagsuppgifter för Zappiamo AB (`Footer`).
- Företagskunder anger organisationsnummer och fakturaadress i `BookingForm`.

## Ton och text

- Skriv på svenska, du-tilltal, korta meningar. Säg vad som händer: "Berätta om festen, se priset direkt och skicka en förfrågan."
- Rubriker får vara lekfulla och korta ("Dansgolvet är ditt."). Knappar börjar med verb ("Boka DJ", "Räkna ut pris").
- Priser i hela kronor med mellanslag: "6 500 kr". Skriv alltid ut om moms ingår.
- Datum: "lör 14 jun 2027", tider "20:00–02:00". Inga emojis.
- Hitta aldrig på betyg, recensioner eller antal spelningar.

## Färg

- `bg` är sidans bakgrund, `surface` för kort och paneler, `surface-raised` för fält och hover inuti kort.
- `ink` för text, `ink-muted` för sekundär text. Använd `ink-muted` bara på `bg` och `surface`.
- `green` är signalen: primärknapp, valt läge, lediga datum, totalpris. Högst ungefär 10 % av en vy. Text på green är alltid `on-green`. Grön text skrivs i `green-text`, aldrig `green`, eftersom den ljusa gröna inte går att läsa på ljus bakgrund.
- `gold` sparsamt: "få datum kvar", aktuellt steg i bokningen, utvalda DJ:s. Text på gold är `on-gold`.
- `danger` (Terrakotta) bara för fel i formulär: kant och prick. Feltexten skrivs i `danger-text`. Använd aldrig danger för "fullbokad", det är inget fel.
- Inga gradienter, inga glödeffekter, inga skuggor. Djup skapas med `surface` mot `bg` och 1 px `border`.

## Länkar

- En länk i löptext är `green-text` och understruken, och blir `ink` vid hover. Det är `.dp-link`, och samma stil är grundregeln för varje `<a>` inuti `.dp` som inte har en egen komponent, så att länkar i CMS-text och formulär aldrig får webbläsarens färger. Grundregeln har specificiteten 0 (`:where()`), så knappar, menyn, sidfoten och andra komponenter går alltid före.
- Varje länkfärg har minst 4,5:1 i kontrast (WCAG 2.1 AA) mot varje bakgrund den kan stå på, i båda temana. En länk i löptext kan stå på `bg`, `surface` och `surface-raised`. Menyn (`Header`) och sidfoten (`Footer`) står bara på `bg`, så deras `ink-muted` prövas bara där.
- Understrykningen gör att en länk i löptext inte skiljs ut bara med färg. Länkar som ser ut som knappar, menyn och sidfoten följer sina komponenter.
- Ändras en färg i `tokens.css` följer `tokens.json` och mejlens färger med.
- Hopplänken "Hoppa till innehållet" är första länken på varje sida och har `.dp-visually-hidden`. När den får fokus med tangentbordet syns den överst till vänster (`space-4` från kanterna) på `surface-raised`, med `space-3` och `space-4` i padding, `radius-sm` och fokusringen (WCAG 2.4.7). Samma läge gäller varje dold länk eller knapp som får fokus. Målet, `<main id="innehall">`, har `tabindex="-1"` så att Enter flyttar fokus dit. Målet får ingen fokusring, så att inte hela innehållet ringas in. Andra element med `tabindex="-1"` som skriptet flyttar fokus till, som rubriken i ett nytt steg och kvittot på Pris och boka, visar fokusringen när besökaren använder tangentbordet (FR-058).

## Typografi

- Space Grotesk (`--font-display`) för rubriker, priser och ordmärket. IBM Plex Sans (`--font-sans`) för all löptext och formulär. IBM Plex Mono (`--font-mono`) för etiketter, taggar, datum och bokningsnummer.
- Medan webbtypsnitten laddas visas reservtypsnitten `Space Grotesk reserv` och `IBM Plex Sans reserv`: Arial, eller Liberation Sans med samma mått, skalad med `size-adjust` så att raderna bryts som i webbtypsnitten och sidan inte hoppar när de kommer. De står i sajtens `static/fonts.css`, efter webbtypsnitten. Ändras ett webbtypsnitt, eller hero-rubrikens storlek, mäts skalningen om.
- Hero-rubriken i `display-xl`, versaler, avslutad med en grön punkt. Sidrubriker i `display` eller `h1`. Hero-rubriken avstavas inte. Under 720 px använder den hela bredden, och `12ch` begränsar den bara på bredare skärmar. `overflow-wrap: anywhere` bryter ett ord som ändå inte ryms. Håll rubrikens längsta ord till tio versaler (som DANSGOLVET) så att den ryms på 320 px.
- Brödtexten (`body`, 18 px) är grundstorleken i `.dp` och gäller löptext, listor och svaren i Vanliga frågor. Ingressen (`lead`) är 20 px. Formulärvärden och övrig text i gränssnittet, som sidhuvudet, formuläret, prisförslaget och sidfoten, utgår från `ui` (16 px), och det gör mejlen också. Presentationen i DJ-korten och texten i utrustningskorten är 16 px.
- Etiketter (`label`) alltid i versaler med spärrning 0.08em.
- Siffror i priser och kalendrar: `font-variant-numeric: tabular-nums`.

## Spacing, form och layout

- 4 px-skala: `space-1` (4) till `space-9` (96). Kort har `space-5` padding, sektioner `space-9` mellanrum på desktop och `space-8` på mobil.
- Radier: `radius-sm` (8 px) för knappar och fält, `radius-md` (12 px) för kort, `radius-pill` för taggar och brickor.
- Knappar och fält är `control-height` (48 px) höga.
- Innehållet ligger i en behållare på max `container` (1200 px).
- Fokus: 2 px `focus-ring` med 2 px avstånd på allt som går att klicka. Ta aldrig bort det.

## Bilder och ikoner

- Använd riktiga foton från spelningar, beskurna 4:3 i DJ-korten. Inga stockfoton.
- Vanlig bildbehandling är okej: beskärning, ljus och färg, och oskärpa för att skydda gäster (till exempel kort skärpedjup). Generativ redigering som lägger till, tar bort eller ritar om innehåll är inte okej, och inte heller AI-genererade bilder på DJ:s. Kunden ska se hur det faktiskt ser ut när DJ Piggvar spelar.
- Gäster som syns ska inte gå att känna igen, om de inte har godkänt att bilden används. Ta bort all metadata, även GPS-position, innan en bild publiceras.
- När foto saknas: vinylplatshållaren `.dp-vinyl` i DJCard.
- Ikoner: Material Symbols Rounded, vikt 400, 24 px, i `ink`. Samma val som Zappiamo.

## Logotyp

- DJ Piggvars logotyp är det handritade ordmärket med piggvarsskelettet (original: Logotyp_DjPiggvar.eps, 2014). Den finns i gruppen DJ Piggvar som SVG och PNG.
- Använd `DJ_Piggvar_Logotyp_Ljus` (vit) på `bg` i Klubb och `DJ_Piggvar_Logotyp_Mork` (Grafitbas) i Dag. Inga andra färger, ingen grön logga.
- Logotypen är systemets enda handritade element. Låt den stå mot den geometriska typografin: sätt aldrig rubriker i ett handskrivet typsnitt för att matcha den.
- Minsta höjd 40 px på skärm. Frizon minst höjden på "DJ" runt om. Sträck, luta, skugga eller beskär den aldrig, och lägg den inte på foton utan `overlay`.
- `DJ_Piggvar_Ikon.svg` är en förenklad, kvadratisk variant för favicon och andra ytor under minsta höjden: piggvarsskelettet med handritade kurvor och en glad mun, som hoppar med huvudet 30 grader uppåt, i `ink` på en rundad kvadrat i `bg` (temat Klubbs färger i båda temana). Ägaren valde den bland fem förslag 2026-12-25 (T356). Ritas inte om utan ägarens beslut, och används inte i stället för logotypen där den får plats. Ikonen är det enda stället där fisken lutar: logotypen själv lutas aldrig.
- Zappiamos logotyp (gruppen Logotyper) visas i sidfoten med texten "En del av Zappiamo": invers i Klubb, primär i Dag.

## Tillägg utöver Zappiamos palett

Systemet lägger till några toner som inte finns i Zappiamos grafiska profil, för att klara kontrastkraven i ett webbgränssnitt: `surface-raised`, `border` (mörk variant), `green-text` och `gold-text` i Dag, `danger-text` och `overlay`. Övriga färger är Zappiamos exakta värden.
