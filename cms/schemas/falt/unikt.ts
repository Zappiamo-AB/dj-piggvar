// Reglerna att ett fält har ett unikt värde bland dokumenten av samma typ. Utkastet och den
// publicerade versionen av samma dokument räknas som ett.
import type { CustomValidator, SanityDocument, ValidationContext } from "sanity";
import { type Svar, UTKAST, publiceratId } from "./regler.ts";

// Villkoret för de andra dokumenten av samma typ. Parametrarna kommer från `parametrarna`.
const ANDRA_DOKUMENT = "_type == $typ && !(_id in [$publicerat, $utkast])";

function parametrarna(dokument: SanityDocument): Record<string, string> {
  const publicerat = publiceratId(dokument._id);
  return { typ: dokument._type, publicerat, utkast: `${UTKAST}${publicerat}` };
}

function klienten(sammanhang: ValidationContext) {
  return sammanhang.getClient({ apiVersion: "2025-02-19" });
}

export function arUnikt(falt: string): CustomValidator<string | undefined> {
  return async (varde, sammanhang) => {
    if (varde === undefined || sammanhang.document === undefined) return true;
    const unikt = await klienten(sammanhang).fetch<boolean>(
      `!defined(*[${ANDRA_DOKUMENT} && ${falt} == $varde][0]._id)`,
      { ...parametrarna(sammanhang.document), varde },
    );
    return unikt ? true : "Värdet finns redan i ett annat dokument.";
  };
}

// Namnet så som bygget jämför det: utan blanksteg först och sist och utan skillnad på gemener
// och versaler (T412).
function jamforbart(namn: string): string {
  return namn.trim().toLowerCase();
}

// Namnen jämförs här och inte i frågan, eftersom GROQ inte kan ta bort blanksteg först och sist.
export async function arUniktDjnamn(
  namn: string | undefined,
  sammanhang: ValidationContext,
): Promise<Svar> {
  if (namn === undefined || sammanhang.document === undefined) return true;
  const andraNamn = await klienten(sammanhang).fetch<string[]>(
    `*[${ANDRA_DOKUMENT} && defined(namn)].namn`,
    parametrarna(sammanhang.document),
  );
  const upptaget = andraNamn.some((annat) => jamforbart(annat) === jamforbart(namn));
  return upptaget ? "Namnet finns redan hos en annan DJ. Välj ett annat namn." : true;
}
