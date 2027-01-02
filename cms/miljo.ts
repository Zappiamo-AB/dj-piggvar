// Vilken miljö Studio redigerar (T461, research R31). Båda Studiorna ser annars likadana ut, så
// allt som inte är produktionen märks som test, också ett okänt eller tomt projekt-id.
import { type ComponentType, type ReactElement, createElement } from "react";

const PRODUKTIONENS_PROJEKT_ID = "f43iy1ga";

// Färgerna har minst 3:1 i kontrast mot både vit och nästan svart bakgrund, och bokstaven har
// minst 4,5:1 mot rutan.
const VARNINGSFARG = "#c2410c";
const BOKSTAVENS_FARG = "#ffffff";

interface Utseende {
  title: string;
  icon?: ComponentType;
}

// En orange ruta med ett T. Ordet TEST skulle bli oläsligt i menyns storlek och står i titeln.
function Testikon(): ReactElement {
  const ruta = createElement("rect", { width: 32, height: 32, rx: 4, fill: VARNINGSFARG });
  const bokstav = createElement(
    "text",
    {
      x: 16,
      y: 25,
      textAnchor: "middle",
      fontFamily: "sans-serif",
      fontSize: 25,
      fontWeight: 700,
      fill: BOKSTAVENS_FARG,
    },
    "T",
  );
  return createElement(
    "svg",
    { viewBox: "0 0 32 32", width: "100%", height: "100%", xmlns: "http://www.w3.org/2000/svg" },
    ruta,
    bokstav,
  );
}

export function utseende(projektId: string): Utseende {
  if (projektId === PRODUKTIONENS_PROJEKT_ID) return { title: "DJ Piggvar" };
  return { title: "DJ Piggvar (TEST)", icon: Testikon };
}
