// Kalkylatorns skript (FR-010, T052). Formuläret fungerar utan skriptet: då svarar API:t med
// en ny sida. Med skriptet räknas priset om efter varje ändring utan att sidan laddas om.
// Texterna kommer från sidan (data-text-*), aldrig från skriptet.

import { element, rensaFaltfel, visaFaltfel } from "./falt.js";
import { forvalFranLank } from "./forval.js";

// Fälten som kalkylatorn räknar på. Förfrågans fel vid andra fält rörs inte här.
const KALKYLATORNS_FALT = ["eventtyp", "datum", "starttid", "timmar", "postnummer", "tillval"];

type Prisrad = { text: string; belopp_inkl_moms: number | null };

type Prisforslag = {
  rader: Prisrad[];
  moms: number;
  summa_inkl_moms: number;
  prisversion: string;
  exklusive_resa: boolean;
  exklusive_tillval: string[];
};

type Svar =
  | { slag: "forslag"; forslag: Prisforslag }
  | { slag: "falt"; fel: Record<string, string> }
  | { slag: "allmant"; meddelande: string };

const FORDROJNING_MS = 250;

const kronor = (belopp: number): string =>
  `${belopp.toLocaleString("sv-SE").replace(/[  ]/g, " ")} kr`;

// --- Formuläret in ----------------------------------------------------------------------------

function formularTillJson(formular: HTMLFormElement): Record<string, unknown> {
  const data = new FormData(formular);
  return {
    eventtyp: data.get("eventtyp"),
    datum: data.get("datum"),
    starttid: data.get("starttid"),
    timmar: Number(data.get("timmar")),
    postnummer: data.get("postnummer"),
    tillval: data.getAll("tillval"),
  };
}

// Räkna bara om automatiskt när datum, ett helt postnummer och en speltid inom gränserna finns,
// så att besökaren inte får fel mitt i skrivandet (till exempel "1" på väg till "12" timmar).
// Knappen räknar alltid och visar då felen.
function ifylltNog(formular: HTMLFormElement): boolean {
  const data = new FormData(formular);
  const postnummer = String(data.get("postnummer") ?? "").replace(/\s/g, "");
  return Boolean(data.get("datum")) && /^\d{5}$/.test(postnummer) && timmarInomGranserna(formular);
}

function timmarInomGranserna(formular: HTMLFormElement): boolean {
  const timmar = formular.querySelector<HTMLInputElement>("input[name=timmar]");
  return timmar?.validity.valid ?? true; // min och max kommer från prisreglerna via sidan
}

// --- API:t ------------------------------------------------------------------------------------

function arObjekt(varde: unknown): Record<string, string> | null {
  return typeof varde === "object" ? (varde as Record<string, string> | null) : null;
}

async function hamta(
  formular: HTMLFormElement,
  signal: AbortSignal,
  felText: string,
): Promise<Svar> {
  const svar = await fetch(formular.dataset.prisforslag ?? "", {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(formularTillJson(formular)),
    signal,
  });
  const kropp = (await svar.json().catch(() => ({}))) as Record<string, unknown>;
  if (svar.ok) return { slag: "forslag", forslag: kropp as unknown as Prisforslag };
  const faltfel = svar.status === 422 ? arObjekt(kropp.fel) : null;
  if (faltfel !== null) return { slag: "falt", fel: faltfel };
  const meddelande = typeof kropp.meddelande === "string" ? kropp.meddelande : felText;
  return { slag: "allmant", meddelande };
}

// --- Sidan ut ---------------------------------------------------------------------------------

function rensaResultat(resultat: HTMLElement): void {
  for (const barn of [...resultat.children].slice(1)) barn.remove(); // rubriken står kvar
}

// Märkningen "exklusive <tillval>" för ett tillval utan pris (US1-7, US1-13). Namnet står på
// tillvalets ruta (data-markningsnamn).
function exklusiveText(resultat: HTMLElement, id: string): string {
  const ruta = resultat
    .closest("form")
    ?.querySelector<HTMLInputElement>(`input[name=tillval][value="${CSS.escape(id)}"]`);
  const mall = resultat.dataset.textExklusiveTillval ?? "";
  return mall.replace("{tillval}", ruta?.dataset.markningsnamn ?? "");
}

function visaForslag(resultat: HTMLElement, forslag: Prisforslag): void {
  rensaResultat(resultat);
  const text = resultat.dataset;
  for (const rad of forslag.rader) {
    const raden = element("div", "dp-calc__row");
    raden.append(
      element("span", "", rad.text),
      element("span", "", rad.belopp_inkl_moms === null ? "" : kronor(rad.belopp_inkl_moms)),
    );
    resultat.append(raden);
  }
  const summa = element("div", "dp-calc__total");
  summa.append(
    element("div", "dp-calc__amount", kronor(forslag.summa_inkl_moms)),
    element("div", "dp-hint", (text.textVaravMoms ?? "").replace("{moms}", kronor(forslag.moms))),
  );
  if (forslag.exklusive_resa) summa.append(element("div", "dp-hint", text.textExklusiveResa));
  for (const id of forslag.exklusive_tillval) {
    summa.append(element("div", "dp-hint", exklusiveText(resultat, id)));
  }
  summa.append(element("div", "dp-hint", text.textEjBindande));
  resultat.append(summa);
}

// Förfrågan skickar med summan och prisversionen som visades (research R10).
function meddelaPris(formular: HTMLFormElement, forslag: Prisforslag | null): void {
  formular.dispatchEvent(new CustomEvent("pris", { detail: forslag }));
}

// Ett gammalt prisförslag får inte stå kvar när valen inte längre räcker för ett nytt (FR-010).
function visaTomt(resultat: HTMLElement): void {
  rensaResultat(resultat);
  resultat.append(element("p", "dp-hint", resultat.dataset.textTomt));
}

function visaAllmantFel(resultat: HTMLElement, meddelande: string): void {
  rensaResultat(resultat);
  resultat.append(element("p", "dp-error", meddelande));
}

// --- Tillval som kräver andra (US1-8) ----------------------------------------------------------

function uppdateraKrav(formular: HTMLFormElement): void {
  const valda = new Set(new FormData(formular).getAll("tillval").map(String));
  for (const ruta of formular.querySelectorAll<HTMLInputElement>("input[data-kraver]")) {
    const uppfyllt = (ruta.dataset.kraver ?? "").split(" ").every((id) => valda.has(id));
    ruta.disabled = !uppfyllt;
    if (!uppfyllt) ruta.checked = false;
  }
}

// --- Tillval per eventtyp (FR-059) -------------------------------------------------------------

// En ruta med data-eventtyper finns bara för de eventtyperna. Utan vald eventtyp visas alla.
function finnsForEventtypen(ruta: HTMLInputElement, eventtyp: string): boolean {
  const eventtyper = ruta.dataset.eventtyper;
  return eventtyper === undefined || eventtyp === "" || eventtyper.split(" ").includes(eventtyp);
}

// Döljer och avmarkerar tillvalen som inte finns för eventtypen, och gruppen när inga finns.
// Byter besökaren tillbaka visas tillvalen omarkerade (kantfallet i spec revision 11).
function uppdateraEventtyp(formular: HTMLFormElement): void {
  const grupp = formular.querySelector<HTMLElement>("[data-tillval]");
  if (grupp === null) return;
  const eventtyp = String(new FormData(formular).get("eventtyp") ?? "");
  const rutor = [...grupp.querySelectorAll<HTMLInputElement>("input[name=tillval]")];
  for (const ruta of rutor) {
    const finns = finnsForEventtypen(ruta, eventtyp);
    if (!finns) ruta.checked = false;
    const val = ruta.closest<HTMLElement>(".dp-option");
    if (val !== null) val.hidden = !finns;
  }
  grupp.hidden = rutor.every((ruta) => !finnsForEventtypen(ruta, eventtyp));
}

function arKalkylatorfalt(mal: EventTarget | null): boolean {
  return mal instanceof HTMLInputElement || mal instanceof HTMLSelectElement
    ? KALKYLATORNS_FALT.includes(mal.name)
    : false;
}

// --- Kalkylatorn ------------------------------------------------------------------------------

function kalkylator(formular: HTMLFormElement, resultat: HTMLElement): void {
  const felText = resultat.dataset.textFel ?? "";
  let pagaende: AbortController | null = null;
  let timer: number | undefined;

  async function raknaUt(): Promise<void> {
    pagaende?.abort();
    const kontroll = new AbortController();
    pagaende = kontroll;
    try {
      const svar = await hamta(formular, kontroll.signal, felText);
      if (kontroll.signal.aborted) return; // valen har ändrats sedan anropet skickades
      rensaFaltfel(formular, KALKYLATORNS_FALT);
      if (svar.slag === "forslag") {
        visaForslag(resultat, svar.forslag);
        meddelaPris(formular, svar.forslag);
      } else if (svar.slag === "falt") {
        rensaResultat(resultat); // inget prisförslag när ett fält är fel (US1-9, US1-10)
        meddelaPris(formular, null);
        visaFaltfel(formular, svar.fel, "kalkylator");
      } else {
        visaAllmantFel(resultat, svar.meddelande);
      }
    } catch {
      if (!kontroll.signal.aborted) visaAllmantFel(resultat, felText);
    }
  }

  function andrat(handelse: Event): void {
    if (arKalkylatorfalt(handelse.target)) raknaOm(); // förfrågans fält ändrar inte priset
  }

  function raknaOm(): void {
    uppdateraEventtyp(formular);
    uppdateraKrav(formular);
    window.clearTimeout(timer);
    pagaende?.abort(); // svaret gäller val som inte längre stämmer (FR-010)
    if (ifylltNog(formular)) {
      timer = window.setTimeout(() => void raknaUt(), FORDROJNING_MS);
      return;
    }
    visaTomt(resultat);
    meddelaPris(formular, null);
  }

  const forvald = forvalFranLank(formular, window.location.search);
  uppdateraEventtyp(formular);
  uppdateraKrav(formular);
  formular.addEventListener("input", andrat);
  formular.addEventListener("change", andrat);
  if (forvald) raknaOm(); // länkens värden ger ett prisförslag direkt
  // Förfrågan visar ett nytt pris efter 409 pris_andrat (research R10).
  formular.addEventListener("nyttpris", (handelse) => {
    visaForslag(resultat, (handelse as CustomEvent<Prisforslag>).detail);
  });
}

for (const formular of document.querySelectorAll<HTMLFormElement>("form[data-kalkylator]")) {
  const resultat = formular.querySelector<HTMLElement>("[data-resultat]");
  if (resultat !== null) kalkylator(formular, resultat);
}
