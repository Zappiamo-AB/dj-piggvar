// Regeln för DJ-sidans slug (contracts/innehallsmodell.md, *dj*, research R21): bara gemener,
// siffror och bindestreck, och en varning om sluggen ändras efter publicering, eftersom
// adressen då byts.
import type { CustomValidator, Slug } from "sanity";
import { type Svar, UTKAST, publiceratId } from "./falt/regler.ts";

const TILLATNA_TECKEN = /^[a-z0-9-]+$/;

export function slugensTecken(slug: Slug | undefined): Svar {
  if (slug?.current === undefined || TILLATNA_TECKEN.test(slug.current)) return true;
  return "Bara gemener a–z, siffror och bindestreck.";
}

// Sluggen i den publicerade versionen, när dokumentet är ett utkast. Ett publicerat dokument
// jämförs inte med sig självt.
export const oforandradEfterPublicering: CustomValidator<Slug | undefined> = async (
  slug,
  sammanhang,
) => {
  const id = sammanhang.document?._id ?? "";
  if (!id.startsWith(UTKAST) || slug?.current === undefined) return true;
  const publicerad = await sammanhang
    .getClient({ apiVersion: "2025-02-19" })
    .fetch<string | null>("*[_id == $id][0].slug.current", { id: publiceratId(id) });
  if (publicerad === null || publicerad === slug.current) return true;
  return `Adressen ändras från /dj/${publicerad}/. Den gamla adressen ska då omdirigeras (R21).`;
};
