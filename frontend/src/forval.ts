// Förval av kalkylatorn från frågesträngen (US3-4, US2-11, FR-057). Länken i bekräftelsemejlet
// har eventtyp, datum, starttid, timmar, postnummer och tillval. Ett värde som inte är giltigt
// ignoreras, och de andra fylls i. Inga personuppgifter finns i länken.

const DATUM = /^(\d{4})-(\d{2})-(\d{2})$/;
const STARTTID = /^([01]\d|2[0-3]):[0-5]\d$/;
const POSTNUMMER = /^\d{5}$/;
const HELTAL = /^\d{1,3}$/;

type Falt = { element: HTMLInputElement; varde: string };
// En tolkning returnerar värdet som ska fyllas i, eller null när värdet inte är giltigt.
type Tolkning = (falt: Falt) => string | null;

function senasteDatum(idag: Date): Date {
  const grans = new Date(idag.getFullYear() + 2, idag.getMonth(), idag.getDate());
  const hoppadeTillMars = grans.getMonth() !== idag.getMonth(); // 29 februari: samma regel som servern
  return hoppadeTillMars ? new Date(idag.getFullYear() + 2, 1, 28) : grans;
}

function tolkaDatum({ varde }: Falt): string | null {
  const traff = DATUM.exec(varde);
  if (traff === null) return null;
  const [ar = 0, manad = 0, dag = 0] = traff.slice(1).map(Number);
  const datum = new Date(ar, manad - 1, dag);
  const arRiktigt = datum.getMonth() === manad - 1 && datum.getDate() === dag;
  const idag = new Date(new Date().setHours(0, 0, 0, 0));
  const inomGranserna = datum >= idag && datum <= senasteDatum(idag);
  return arRiktigt && inomGranserna ? varde : null;
}

function tolkaStarttid({ varde }: Falt): string | null {
  return STARTTID.test(varde) ? varde : null;
}

function tolkaTimmar({ element, varde }: Falt): string | null {
  if (!HELTAL.test(varde)) return null;
  const inom = Number(varde) >= Number(element.min) && Number(varde) <= Number(element.max);
  return inom ? varde : null;
}

// Servern tar bort alla blanksteg, så förvalet gör det också.
function tolkaPostnummer({ varde }: Falt): string | null {
  const siffror = varde.replace(/\s/g, "");
  return POSTNUMMER.test(siffror) ? siffror : null;
}

const TOLKNINGAR: Record<string, Tolkning> = {
  datum: tolkaDatum,
  starttid: tolkaStarttid,
  timmar: tolkaTimmar,
  postnummer: tolkaPostnummer,
};

function hittaFalt(formular: HTMLFormElement, lank: URLSearchParams, namn: string): Falt | null {
  const element = formular.querySelector<HTMLInputElement>(`input[name=${namn}]`);
  const varde = lank.get(namn);
  return element === null || varde === null ? null : { element, varde };
}

function forvalTextfalt(formular: HTMLFormElement, lank: URLSearchParams, namn: string): boolean {
  const falt = hittaFalt(formular, lank, namn);
  const tolkat = falt && TOLKNINGAR[namn]?.(falt);
  if (!falt || !tolkat) return false;
  falt.element.value = tolkat;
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
    ...Object.keys(TOLKNINGAR).map((namn) => forvalTextfalt(formular, lank, namn)),
    forvalTillval(formular, lank.getAll("tillval")),
  ];
  return ifyllda.includes(true);
}
