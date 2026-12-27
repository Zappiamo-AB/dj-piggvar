// Reglerna som fälten delar (contracts/innehallsmodell.md). Varje regel tar fältets värde och
// svarar `true` när värdet är godkänt, annars med meddelandet som Studio visar vid fältet.

export type Svar = true | string;

// Antalet tecken utan blanksteg först och sist, som bygget räknar (T374). Tecknen räknas som
// i Python, så att ett tecken utanför BMP räknas som ett.
export function antalTecken(text: string | undefined): number {
  return [...(text ?? "").trim()].length;
}

export function langd(min: number, max: number): (text: string | undefined) => Svar {
  return (text) => {
    const antal = antalTecken(text);
    if (antal === 0 && min > 0) return "Obligatoriskt.";
    if (antal < min) return `Minst ${min} tecken, nu ${antal}.`;
    if (antal > max) return `Högst ${max} tecken, nu ${antal}.`;
    return true;
  };
}

// Ett belopp är en siffra följd av "kr" eller "kronor" (FR-032). Ger en varning, inte ett fel.
const BELOPP = /\d\s*kr(onor)?\b/i;

export function utanBelopp(text: string): Svar {
  if (!BELOPP.test(text)) return true;
  return "Skriv inte belopp i texten. Använd platshållaren, till exempel {pris:grundpaket}.";
}

// Värdnamnet i en adress med https, eller undefined när adressen inte är https eller saknar
// värdnamn.
export function httpsVardnamn(adress: string): string | undefined {
  if (!URL.canParse(adress)) return undefined;
  const url = new URL(adress);
  if (url.protocol !== "https:" || url.hostname === "") return undefined;
  return url.hostname;
}

// Utkastets id börjar med `drafts.`, och utan det är det den publicerade versionens id.
export const UTKAST = "drafts.";

export function publiceratId(id: string): string {
  return id.startsWith(UTKAST) ? id.slice(UTKAST.length) : id;
}

// Sant när värdnamnet är domänen eller en underdomän till den.
export function horTillDoman(vardnamn: string, doman: string): boolean {
  return vardnamn === doman || vardnamn.endsWith(`.${doman}`);
}

// Ett samtycke eller tillstånd: kunden måste ha godkänt (rutan ikryssad).
export function godkant(ikryssad: boolean | undefined): Svar {
  return ikryssad === true ? true : "Kunden måste ha godkänt.";
}

// Ett datum som `ÅÅÅÅ-MM-DD` efter dagens datum.
export function iFramtiden(datum: string, idag: Date = new Date()): boolean {
  return datum > idag.toISOString().slice(0, 10);
}
