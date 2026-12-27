// Regeln att ett fält har ett unikt värde bland dokumenten av samma typ. Utkastet och den
// publicerade versionen av samma dokument räknas som ett.
import type { CustomValidator } from "sanity";
import { UTKAST, publiceratId } from "./regler.ts";

export function arUnikt(falt: string): CustomValidator<string | undefined> {
  return async (varde, sammanhang) => {
    if (varde === undefined || sammanhang.document === undefined) return true;
    const publicerat = publiceratId(sammanhang.document._id);
    const unikt = await sammanhang
      .getClient({ apiVersion: "2025-02-19" })
      .fetch<boolean>(
        `!defined(*[_type == $typ && ${falt} == $varde && !(_id in [$publicerat, $utkast])][0]._id)`,
        {
          typ: sammanhang.document._type,
          varde,
          publicerat,
          utkast: `${UTKAST}${publicerat}`,
        },
      );
    return unikt ? true : "Värdet finns redan i ett annat dokument.";
  };
}
