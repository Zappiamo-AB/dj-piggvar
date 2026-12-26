// En mix på DJ-sidan (contracts/innehallsmodell.md, *Mix*, FR-037). Tjänsten bestäms av värden,
// och bara SoundCloud, Mixcloud och Spotify är tillåtna.
import { defineArrayMember, defineField } from "sanity";
import { type Svar, httpsVardnamn, langd } from "./falt/regler.ts";

// Värdarna, och för SoundCloud och Mixcloud också med www framför.
const TILLATNA_VARDAR = ["soundcloud.com", "mixcloud.com", "open.spotify.com"];

function arTillatenVard(vardnamn: string): boolean {
  return TILLATNA_VARDAR.some((vard) => vardnamn === vard || vardnamn === `www.${vard}`);
}

export function tillatenMix(url: string | undefined): Svar {
  const vardnamn = httpsVardnamn(url ?? "");
  if (vardnamn === undefined) return "Adressen ska börja med https:// och ha ett värdnamn.";
  if (arTillatenVard(vardnamn)) return true;
  return `Mixen ska ligga på ${TILLATNA_VARDAR.join(", ")}, inte ${vardnamn}.`;
}

export const mix = defineArrayMember({
  name: "mix",
  title: "Mix",
  type: "object",
  fields: [
    defineField({
      name: "titel",
      title: "Titel",
      type: "string",
      validation: (regel) => regel.custom<string>(langd(1, 100)),
    }),
    defineField({
      name: "url",
      title: "Adress",
      type: "url",
      validation: (regel) => regel.custom<string>(tillatenMix),
    }),
  ],
  preview: { select: { title: "titel", subtitle: "url" } },
});
