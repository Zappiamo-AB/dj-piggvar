// Gemensamma hjälpmedel för kalkylatorn och förfrågan: element och fel vid fältet.
// Texterna kommer från sidan, aldrig från skriptet.

export function element(tagg: string, klass: string, text = ""): HTMLElement {
  const nytt = document.createElement(tagg);
  nytt.className = klass;
  nytt.textContent = text;
  return nytt;
}

function felElement(formular: HTMLFormElement, namn: string): HTMLElement | null {
  return formular.querySelector<HTMLElement>(`[data-fel="${namn}"]`);
}

// Tar bort felet vid ett fält, eller vid alla fält i `namn` när fler anges.
export function rensaFaltfel(formular: HTMLFormElement, namn: readonly string[]): void {
  for (const falt of namn) {
    felElement(formular, falt)?.remove();
    for (const kontroll of formular.querySelectorAll(`[name="${falt}"]`)) {
      kontroll.closest(".dp-field")?.classList.remove("dp-field--error");
      kontroll.removeAttribute("aria-invalid");
      kontroll.removeAttribute("aria-describedby");
    }
  }
}

export function visaFaltfel(formular: HTMLFormElement, fel: Record<string, string>): void {
  for (const [namn, meddelande] of Object.entries(fel)) {
    const kontroll = formular.querySelector<HTMLElement>(`[name="${namn}"]`);
    const falt = kontroll?.closest(".dp-field");
    if (!kontroll || !falt) continue;
    rensaFaltfel(formular, [namn]);
    const felet = element("span", "dp-error", meddelande);
    felet.id = `fel-${namn}`;
    felet.dataset.fel = namn;
    falt.classList.add("dp-field--error");
    falt.append(felet);
    markeraKontroll(kontroll, namn, felet.id);
  }
}

// Gruppen för tillval har ingen enskild kontroll att markera.
function markeraKontroll(kontroll: HTMLElement, namn: string, felId: string): void {
  if (namn === "tillval") return;
  kontroll.setAttribute("aria-invalid", "true");
  kontroll.setAttribute("aria-describedby", felId);
}
