// Kalkylatorns skript (FR-010, T052). Formuläret fungerar utan skriptet: då svarar API:t med
// en ny sida. Med skriptet räknas priset om efter varje ändring utan att sidan laddas om.
// Texterna kommer från sidan (data-text-*), aldrig från skriptet.

type Prisrad = { text: string; belopp_inkl_moms: number | null };

type Prisforslag = {
  rader: Prisrad[];
  moms: number;
  summa_inkl_moms: number;
  exklusive_resa: boolean;
  exklusive_silent_disco: boolean;
};

type Svar =
  | { slag: "forslag"; forslag: Prisforslag }
  | { slag: "falt"; fel: Record<string, string> }
  | { slag: "allmant"; meddelande: string };

const FORDROJNING_MS = 250;

const kronor = (belopp: number): string =>
  `${belopp.toLocaleString("sv-SE").replace(/[  ]/g, " ")} kr`;

function element(tagg: string, klass: string, text = ""): HTMLElement {
  const nytt = document.createElement(tagg);
  nytt.className = klass;
  nytt.textContent = text;
  return nytt;
}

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
  const svar = await fetch(formular.action, {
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
  if (forslag.exklusive_silent_disco) {
    summa.append(element("div", "dp-hint", text.textExklusiveSilentDisco));
  }
  summa.append(element("div", "dp-hint", text.textEjBindande));
  resultat.append(summa);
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

function rensaFaltfel(formular: HTMLFormElement): void {
  for (const fel of formular.querySelectorAll("[data-fel]")) fel.remove();
  for (const falt of formular.querySelectorAll(".dp-field--error")) {
    falt.classList.remove("dp-field--error");
  }
  for (const kontroll of formular.querySelectorAll("[aria-invalid]")) {
    kontroll.removeAttribute("aria-invalid");
    kontroll.removeAttribute("aria-describedby");
  }
}

function visaFaltfel(formular: HTMLFormElement, fel: Record<string, string>): void {
  for (const [namn, meddelande] of Object.entries(fel)) {
    const kontroll = formular.querySelector<HTMLElement>(`[name="${namn}"]`);
    if (kontroll === null) continue;
    const falt = kontroll.closest(".dp-field");
    if (falt === null) continue;
    const felet = element("span", "dp-error", meddelande);
    felet.id = `fel-${namn}`;
    felet.dataset.fel = namn;
    falt.classList.add("dp-field--error");
    falt.append(felet);
    if (namn !== "tillval") {
      kontroll.setAttribute("aria-invalid", "true");
      kontroll.setAttribute("aria-describedby", felet.id);
    }
  }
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

// --- Förval från ?eventtyp= (US3-4) ------------------------------------------------------------

function forvalEventtyp(formular: HTMLFormElement): void {
  const onskad = new URLSearchParams(window.location.search).get("eventtyp");
  const lista = formular.querySelector<HTMLSelectElement>("select[name=eventtyp]");
  if (onskad === null || lista === null) return;
  if ([...lista.options].some((val) => val.value === onskad)) lista.value = onskad;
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
      rensaFaltfel(formular);
      if (svar.slag === "forslag") {
        visaForslag(resultat, svar.forslag);
      } else if (svar.slag === "falt") {
        rensaResultat(resultat); // inget prisförslag när ett fält är fel (US1-9, US1-10)
        visaFaltfel(formular, svar.fel);
      } else {
        visaAllmantFel(resultat, svar.meddelande);
      }
    } catch {
      if (!kontroll.signal.aborted) visaAllmantFel(resultat, felText);
    }
  }

  function andrat(): void {
    uppdateraKrav(formular);
    window.clearTimeout(timer);
    pagaende?.abort(); // svaret gäller val som inte längre stämmer (FR-010)
    if (ifylltNog(formular)) {
      timer = window.setTimeout(() => void raknaUt(), FORDROJNING_MS);
      return;
    }
    visaTomt(resultat);
  }

  forvalEventtyp(formular);
  uppdateraKrav(formular);
  formular.addEventListener("input", andrat);
  formular.addEventListener("change", andrat);
  formular.addEventListener("submit", (handelse) => {
    handelse.preventDefault();
    window.clearTimeout(timer);
    void raknaUt();
  });
}

for (const formular of document.querySelectorAll<HTMLFormElement>("form[data-kalkylator]")) {
  const resultat = formular.querySelector<HTMLElement>("[data-resultat]");
  if (resultat !== null) kalkylator(formular, resultat);
}
