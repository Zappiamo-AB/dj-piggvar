// Den sociala länken: tjänsten och adressen (contracts/innehallsmodell.md, *Social länk*).
// Adressen är https, och värdnamnet är tjänstens domän eller en underdomän till den, utom för
// `annan`, där det räcker med https och ett värdnamn.
import { defineField, defineType } from "sanity";
import { type Svar, horTillDoman, httpsVardnamn } from "./regler.ts";

export const TJANSTERNAS_DOMANER: Record<string, readonly string[]> = {
  instagram: ["instagram.com"],
  facebook: ["facebook.com"],
  tiktok: ["tiktok.com"],
  youtube: ["youtube.com", "youtu.be"],
  soundcloud: ["soundcloud.com"],
  mixcloud: ["mixcloud.com"],
  spotify: ["spotify.com"],
  annan: [],
};

interface Lank {
  tjanst?: string;
  url?: string;
}

export function adressenMatcharTjansten(lank: Lank | undefined): Svar {
  const vardnamn = httpsVardnamn(lank?.url ?? "");
  if (vardnamn === undefined) return "Adressen ska börja med https:// och ha ett värdnamn.";
  const domaner = TJANSTERNAS_DOMANER[lank?.tjanst ?? ""];
  if (domaner === undefined) return "Välj en tjänst.";
  if (domaner.length === 0 || domaner.some((d) => horTillDoman(vardnamn, d))) return true;
  return `Adressen hör inte till tjänsten ${lank?.tjanst}.`;
}

export const socialLank = defineType({
  name: "social_lank",
  title: "Social länk",
  type: "object",
  fields: [
    defineField({
      name: "tjanst",
      title: "Tjänst",
      type: "string",
      options: { list: Object.keys(TJANSTERNAS_DOMANER) },
      validation: (regel) => regel.required(),
    }),
    defineField({
      name: "url",
      title: "Adress",
      type: "url",
      validation: (regel) =>
        regel.custom<string>((_url, sammanhang) =>
          adressenMatcharTjansten(sammanhang.parent as Lank | undefined),
        ),
    }),
  ],
  preview: { select: { title: "tjanst", subtitle: "url" } },
});
