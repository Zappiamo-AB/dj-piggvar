// Kalkylatorns skript (FR-010). Skickar formuläret som JSON och visar priset utan omladdning.
// SPÅRLJUS (research R28): visar bara totalsumman. Raderna, fel per fält och
// fördröjning vid ändring kommer i US1 (T052).

type Prisforslag = {
  summa_inkl_moms: number;
  moms: number;
  rader: { text: string; belopp_inkl_moms: number | null }[];
};

const kronor = (belopp: number): string =>
  `${belopp.toLocaleString("sv-SE").replace(/ /g, " ")} kr`;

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

async function raknaUt(formular: HTMLFormElement, resultat: HTMLOutputElement): Promise<void> {
  const svar = await fetch(formular.action, {
    method: "POST",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(formularTillJson(formular)),
  });
  if (!svar.ok) {
    resultat.textContent = "Något gick fel. Försök igen om en stund.";
    return;
  }
  const forslag = (await svar.json()) as Prisforslag;
  resultat.textContent = `${kronor(forslag.summa_inkl_moms)} inkl. moms`;
}

for (const formular of document.querySelectorAll<HTMLFormElement>("form[data-kalkylator]")) {
  const resultat = formular.querySelector<HTMLOutputElement>("output[data-resultat]");
  if (resultat === null) continue;
  formular.addEventListener("submit", (handelse) => {
    handelse.preventDefault();
    void raknaUt(formular, resultat);
  });
}
