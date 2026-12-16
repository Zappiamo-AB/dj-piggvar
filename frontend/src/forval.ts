// Förval av kalkylatorn från frågesträngen (US3-4, US2-11, FR-057). Länken i bekräftelsemejlet
// har eventtyp, datum, starttid, timmar, postnummer och tillval. Ett värde som inte är giltigt
// ignoreras, och de andra fylls i. Inga personuppgifter finns i länken.

const DATUM = /^(\d{4})-(\d{2})-(\d{2})$/;
const STARTTID = /^([01]\d|2[0-3]):[0-5]\d$/;
const POSTNUMMER = /^\d{3} ?\d{2}$/;
const HELTAL = /^\d{1,3}$/;

function arKommandeDatum(varde: string): boolean {
  const traff = DATUM.exec(varde);
  if (traff === null) return false;
  const [ar = 0, manad = 0, dag = 0] = traff.slice(1).map(Number);
  const datum = new Date(ar, manad - 1, dag);
  const arRiktigt = datum.getMonth() === manad - 1 && datum.getDate() === dag;
  const idag = new Date().setHours(0, 0, 0, 0);
  return arRiktigt && datum.getTime() >= idag;
}

function arTimmarInomGranserna(varde: string, falt: HTMLInputElement): boolean {
  if (!HELTAL.test(varde)) return false;
  return Number(varde) >= Number(falt.min) && Number(varde) <= Number(falt.max);
}

type Regel = (varde: string, falt: HTMLInputElement) => boolean;

const REGLER: Record<string, Regel> = {
  datum: arKommandeDatum,
  starttid: (varde) => STARTTID.test(varde),
  timmar: arTimmarInomGranserna,
  postnummer: (varde) => POSTNUMMER.test(varde),
};

function forvalTextfalt(formular: HTMLFormElement, lank: URLSearchParams, namn: string): boolean {
  const varde = lank.get(namn);
  const falt = formular.querySelector<HTMLInputElement>(`input[name=${namn}]`);
  if (varde === null || falt === null || !REGLER[namn]?.(varde, falt)) return false;
  falt.value = varde;
  return true;
}

function forvalEventtyp(formular: HTMLFormElement, varde: string | null): boolean {
  const lista = formular.querySelector<HTMLSelectElement>("select[name=eventtyp]");
  if (lista === null || varde === null) return false;
  if (![...lista.options].some((val) => val.value === varde)) return false;
  lista.value = varde;
  return true;
}

function forvalTillval(formular: HTMLFormElement, valda: string[]): boolean {
  let fyllt = false;
  for (const ruta of formular.querySelectorAll<HTMLInputElement>("input[name=tillval]")) {
    if (!valda.includes(ruta.value)) continue;
    ruta.checked = true; // Tillval som kräver andra avmarkeras sedan av uppdateraKrav
    fyllt = true;
  }
  return fyllt;
}

// Returnerar sant när något värde fylldes i, så att kalkylatorn räknar om.
export function forvalFranLank(formular: HTMLFormElement, sokstrang: string): boolean {
  const lank = new URLSearchParams(sokstrang);
  const ifyllda = [
    forvalEventtyp(formular, lank.get("eventtyp")),
    ...Object.keys(REGLER).map((namn) => forvalTextfalt(formular, lank, namn)),
    forvalTillval(formular, lank.getAll("tillval")),
  ];
  return ifyllda.includes(true);
}
